"""Argument schemas for the agent tools, and the structured tool error.

The registry validates the model's arguments against these models, and the
function declarations sent to the LLM are generated from them, so the schema the
model sees and the schema code enforces cannot drift apart. getLinks has no
model here: its allowed types come from links.yaml (see links.py).
"""

from pydantic import BaseModel, ConfigDict, Field


class ToolError(Exception):
    """Raised by a handler; the registry turns it into {"error": code, "details": ...}."""

    def __init__(self, code: str, details: str):
        super().__init__(details)
        self.code = code
        self.details = details


class Args(BaseModel):
    model_config = ConfigDict(extra="forbid")  # an invented argument is an error, not ignored


class SearchProjectsArgs(Args):
    query: str | None = Field(default=None, description="Words to match against project names, summaries and technologies.")
    tech: str | None = Field(default=None, description="One technology name, for example 'Redis'.")


class GetProjectDetailArgs(Args):
    project_id: str = Field(description="Project id as returned by searchProjects.")
    section: str = Field(
        description="One of: Overview, Architecture, Key decisions, Limitations, Testing; or an exact section heading."
    )


class CheckAvailabilityArgs(Args):
    # strings, not dates: the handler parses them, so a bad value comes back to the model as a tool error
    date_from: str | None = Field(default=None, description="First day to look at, YYYY-MM-DD, in the visitor's timezone. Omit to start today.")
    date_to: str | None = Field(default=None, description="Last day to look at, YYYY-MM-DD, in the visitor's timezone. Omit to look as far ahead as bookings are allowed.")
    time_from: str | None = Field(default=None, description="Earliest start time, HH:MM 24-hour, in the visitor's timezone. For 'afternoon' use 12:00. For an exact time such as 3 PM, set time_from and time_to both to 15:00. Omit if no time was named.")
    time_to: str | None = Field(default=None, description="Latest start time, HH:MM 24-hour, in the visitor's timezone. For 'afternoon' use 17:00. For an exact time, the same as time_from. Omit if no time was named.")


class StartBookingArgs(Args):
    slot_id: str = Field(description="The slot_id exactly as checkAvailability returned it, for example 2026-11-10T04:30Z.")


class CancelBookingArgs(Args):
    """No arguments: the booking is found from the session, never named by the model."""


class GetSkillsArgs(Args):
    skill: str | None = Field(
        default=None,
        description="The skill or technology the visitor named. Omit only when the visitor asks for all skills.",
    )
