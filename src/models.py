from typing import Any, Dict, List, Optional
from pydantic import BaseModel, Field, field_validator, ValidationError
import re


class SimInfo(BaseModel):
    i_sim_card: Optional[int] = None
    imsi: Optional[str] = None

    @field_validator("i_sim_card")
    @classmethod
    def i_sim_card_int(cls, v):
        if v is None:
            return v
        if not isinstance(v, int):
            raise ValueError("pb_data.sim_info.i_sim_card must be integer")
        return v

    @field_validator("imsi")
    @classmethod
    def imsi_valid(cls, v):
        if v is None:
            return v
        if not re.match(r"^[0-9]{15}$", v):
            raise ValueError("pb_data.sim_info.imsi must be 15 digits")
        return v


class AccountInfo(BaseModel):
    i_account: Optional[int] = None
    email: Optional[str] = None
    phone1: Optional[str] = None
    firstname: Optional[str] = None
    lastname: Optional[str] = None
    assigned_addons: Optional[List[Any]] = None
    billing_model: Optional[str] = None

    @field_validator("i_account")
    @classmethod
    def i_account_int(cls, v):
        if v is None:
            return v
        if not isinstance(v, int):
            raise ValueError("pb_data.account_info.i_account must be integer")
        return v

    @field_validator("email")
    @classmethod
    def email_valid(cls, v):
        if v is None:
            return v
        if not re.match(r"^[^@\s]+@[^@\s]+\.[^@\s]+$", v):
            raise ValueError("pb_data.account_info.email must be a valid email")
        return v

    @field_validator("phone1")
    @classmethod
    def phone_valid(cls, v):
        if v is None:
            return v
        if not re.match(r"^[0-9]{10}$", v):
            raise ValueError("pb_data.account_info.phone1 must contain exactly 10 digits")
        return v


class EventData(BaseModel):
    event_type: str


class NSPSEvent(BaseModel):
    event_id: str
    data: EventData
    pb_data: Dict[str, Any]

    def to_hubspot_properties(self) -> Dict[str, Any]:
        ai = self.pb_data.get("account_info", {}) or {}
        si = self.pb_data.get("sim_info", {}) or {}

        try:
            account = AccountInfo.model_validate(ai)
            sim = SimInfo.model_validate(si)
        except ValidationError as e:
            # re-raise as ValueError to keep upstream handling simple
            raise ValueError(str(e))

        # required fields for SIM/Created
        if self.data.event_type == "SIM/Created":
            required = ["i_account", "email", "phone1", "firstname", "lastname", "assigned_addons", "i_sim_card", "imsi", "billing_model"]
            for f in required:
                if f in ("i_sim_card", "imsi"):
                    if getattr(sim, f if f != "i_sim_card" else "i_sim_card") is None:
                        raise ValueError(f"{f} is required for SIM/Created")
                else:
                    if ai.get(f) is None:
                        raise ValueError(f"{f} is required for SIM/Created")

        # For SIM/Updated email is required
        if self.data.event_type == "SIM/Updated":
            if ai.get("email") is None:
                raise ValueError("pb_data.account_info.email is required for SIM/Updated")

        has_add_ons = bool(ai.get("assigned_addons"))

        props = {
            "email": account.email,
            "firstname": account.firstname,
            "lastname": account.lastname,
            "phone": account.phone1,
            "account_id": account.i_account,
            "has_add_ons": has_add_ons,
            "sim_card_id": sim.i_sim_card,
            "imsi": sim.imsi,
            "type": (account.billing_model or "").upper().replace("_", " ") if account.billing_model else None,
        }

        # Remove None values to avoid sending empty properties
        return {k: v for k, v in props.items() if v is not None}
