"""Explicit write contracts for the curated knowledge base."""
from typing import Annotated, Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, StrictBool


class Input(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True, str_min_length=1)


class Mapping(Input):
    group: int = Field(gt=0, le=32767)
    certainty: Literal["definite", "probable", "possible"]
    source: Literal["FDA", "EFSA", "CODEX", "MANUFACTURER", "TEAM_REVIEW"]
    note: str = Field(min_length=5, max_length=1000)


class Details(Input):
    category: int = Field(gt=0, le=32767)
    concern: int = Field(ge=1, le=3)


class Ingredient(Input):
    action: Literal["create"]
    slug: str = Field(pattern=r"^[a-z0-9]+(_[a-z0-9]+)*$", max_length=80)
    name: str = Field(max_length=150)
    kind: Literal["neutral", "allergen_source", "additive"]
    explanation: str = Field(max_length=2000)
    e_number: str | None = Field(None, pattern=r"^E[0-9]{3,4}[a-z]{0,3}$")
    details: Details | None = None
    mapping: Mapping | None = None


class Edit(Input):
    action: Literal["edit"]
    ingredient_id: UUID
    explanation: str = Field(max_length=2000)
    details: Details | None = None


class Group(Input):
    action: Literal["group"]
    code: str = Field(max_length=30, pattern=r"^[A-Z][A-Z_]*$")
    name: str = Field(max_length=80)
    description: str = Field(max_length=2000)
    icon: str = Field(max_length=50)
    major: StrictBool
    group_id: int | None = Field(None, gt=0, le=32767)


class Alias(Input):
    action: Literal["add_alias", "retire_alias"]
    ingredient_id: UUID
    alias: str = Field(max_length=150)


class Link(Input):
    action: Literal["link", "update_link"]
    ingredient_id: UUID
    mapping: Mapping


class Unlink(Input):
    action: Literal["unlink"]
    ingredient_id: UUID
    group: int = Field(gt=0, le=32767)


class KnowledgeChange(Input):
    version: int = Field(ge=0)
    confirmed: StrictBool
    change: Annotated[Ingredient | Edit | Group | Alias | Link | Unlink, Field(discriminator="action")]
