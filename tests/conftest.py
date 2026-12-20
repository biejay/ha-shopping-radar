"""Shared test fixtures for Einkaufsradar unit and Home Assistant integration tests."""

from __future__ import annotations

import uuid
from unittest.mock import AsyncMock, patch

import pytest
from homeassistant.components import frontend
from homeassistant.components.todo import (
    TodoItem,
    TodoItemStatus,
    TodoListEntity,
    TodoListEntityFeature,
)
from homeassistant.core import HomeAssistant
from homeassistant.helpers import entity_registry as er
from homeassistant.helpers.entity_component import EntityComponent
from homeassistant.setup import async_setup_component

pytest_plugins = ["pytest_homeassistant_custom_component"]


@pytest.fixture(autouse=True)
def auto_enable_custom_integrations(request: pytest.FixtureRequest) -> None:
    """Enable loading custom_components/einkaufsradar in all HA tests."""
    if "hass" in request.fixturenames:
        request.getfixturevalue("enable_custom_integrations")


@pytest.fixture(autouse=True)
def mock_frontend_bundle(request: pytest.FixtureRequest):
    """Initialize frontend data structures without opening real TCP sockets."""
    if "hass" not in request.fixturenames:
        yield
        return
    with patch(
        "homeassistant.components.http.start_http_server_and_save_config",
        new=AsyncMock(),
    ):
        hass: HomeAssistant = request.getfixturevalue("hass")
        hass.config.components.add("frontend")
        hass.data.setdefault(frontend.DATA_PANELS, {})
        hass.data.setdefault(
            frontend.DATA_EXTRA_MODULE_URL,
            frontend.UrlManager(lambda *_: None, []),
        )
        hass.data.setdefault(
            frontend.DATA_EXTRA_JS_URL_ES5,
            frontend.UrlManager(lambda *_: None, []),
        )
        yield


class InMemoryTodoListEntity(TodoListEntity):
    """Controllable in-memory TodoListEntity for end-to-end integration tests."""

    _attr_supported_features = (
        TodoListEntityFeature.CREATE_TODO_ITEM
        | TodoListEntityFeature.UPDATE_TODO_ITEM
        | TodoListEntityFeature.DELETE_TODO_ITEM
        | TodoListEntityFeature.SET_DESCRIPTION_ON_ITEM
    )

    def __init__(
        self,
        unique_id: str,
        name: str,
        initial_items: list[TodoItem] | None = None,
        *,
        hide_completed: bool = False,
    ) -> None:
        self._attr_unique_id = unique_id
        self._attr_name = name
        self._attr_todo_items: list[TodoItem] = list(initial_items or [])
        self.hide_completed = hide_completed

    async def async_create_todo_item(self, item: TodoItem) -> None:
        assert self._attr_todo_items is not None
        new_item = TodoItem(
            uid=item.uid or f"uid-{uuid.uuid4().hex[:8]}",
            summary=item.summary,
            status=item.status or TodoItemStatus.NEEDS_ACTION,
            description=item.description,
        )
        self._attr_todo_items.append(new_item)
        self.async_write_ha_state()

    async def async_update_todo_item(self, item: TodoItem) -> None:
        assert self._attr_todo_items is not None
        for idx, existing in enumerate(self._attr_todo_items):
            if existing.uid == item.uid:
                new_status = item.status or existing.status
                if self.hide_completed and new_status == TodoItemStatus.COMPLETED:
                    self._attr_todo_items.pop(idx)
                else:
                    summary = item.summary if item.summary is not None else existing.summary
                    desc = (
                        item.description if item.description is not None else existing.description
                    )
                    self._attr_todo_items[idx] = TodoItem(
                        uid=existing.uid,
                        summary=summary,
                        status=new_status,
                        description=desc,
                    )
                break
        self.async_write_ha_state()

    async def async_delete_todo_items(self, uids: list[str]) -> None:
        assert self._attr_todo_items is not None
        uid_set = set(uids)
        self._attr_todo_items = [it for it in self._attr_todo_items if it.uid not in uid_set]
        self.async_write_ha_state()

    def set_items_direct(self, items: list[TodoItem]) -> None:
        """Mutate backing items directly (simulating external cloud sync)."""
        if self.hide_completed:
            self._attr_todo_items = [it for it in items if it.status != TodoItemStatus.COMPLETED]
        else:
            self._attr_todo_items = list(items)
        self.async_write_ha_state()


@pytest.fixture
def register_todo_entity(hass: HomeAssistant):
    """Factory fixture registering one or more InMemoryTodoListEntity instances in HA."""
    component_holder: dict[str, EntityComponent[TodoListEntity]] = {}

    async def _register(
        slug: str = "shopping_list",
        name: str = "Einkaufsliste",
        initial_items: list[TodoItem] | None = None,
        *,
        hide_completed: bool = False,
        platform_name: str = "local_todo",
    ) -> InMemoryTodoListEntity:
        if "comp" not in component_holder:
            assert await async_setup_component(hass, "todo", {})
            await hass.async_block_till_done()
            component_holder["comp"] = hass.data["todo"]

        entity = InMemoryTodoListEntity(
            unique_id=f"test_{slug}_uuid",
            name=name,
            initial_items=initial_items,
            hide_completed=hide_completed,
        )
        entity.entity_id = f"todo.{slug}"

        comp = component_holder["comp"]
        await comp.async_add_entities([entity])
        await hass.async_block_till_done()
        entity.registry_entry = er.async_get(hass).async_get(entity.entity_id)
        return entity

    return _register
