import copy
import pytest
from src.models import NSPSEvent


def valid_payload():
    return {
        "event_id": "1",
        "data": {"event_type": "SIM/Created"},
        "pb_data": {
            "account_info": {
                "i_account": 123,
                "email": "example@hubspot.com",
                "phone1": "1234567890",
                "firstname": "Jane",
                "lastname": "Doe",
                "assigned_addons": [1],
                "billing_model": "debit_account",
            },
            "sim_info": {"i_sim_card": 999, "imsi": "123456789012345"},
        },
    }


@pytest.mark.parametrize("field,invalid", [
    ("i_account", "not-an-int"),
    ("email", "not-an-email"),
    ("phone1", "123"),
    ("i_sim_card", "abc"),
    ("imsi", "12345"),
])
def test_invalid_typed_fields_raise(field, invalid):
    p = valid_payload()
    # mutate nested fields
    if field in ("i_sim_card", "imsi"):
        p["pb_data"]["sim_info"][field] = invalid
    else:
        p["pb_data"]["account_info"][field] = invalid

    ev = NSPSEvent.model_validate(p)
    with pytest.raises(ValueError):
        ev.to_hubspot_properties()


@pytest.mark.parametrize("field", ["firstname", "lastname", "assigned_addons", "billing_model"])
def test_missing_required_fields_raise(field):
    p = valid_payload()
    # remove the field to simulate missing required value
    if field in ("firstname", "lastname", "assigned_addons", "billing_model"):
        del p["pb_data"]["account_info"][field]

    ev = NSPSEvent.model_validate(p)
    with pytest.raises(ValueError):
        ev.to_hubspot_properties()
