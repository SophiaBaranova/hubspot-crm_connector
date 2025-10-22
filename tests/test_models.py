from src.models import NSPSEvent


def test_to_hubspot_properties_created():
    payload = {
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

    ev = NSPSEvent.model_validate(payload)
    props = ev.to_hubspot_properties()
    assert props["email"] == "example@hubspot.com"
    assert props["account_id"] == 123
    assert props["has_add_ons"] is True
    assert props["type"] == "DEBIT ACCOUNT"


def test_to_hubspot_properties_updated_requires_email():
    payload = {
        "event_id": "2",
        "data": {"event_type": "SIM/Updated"},
        "pb_data": {"account_info": {}, "sim_info": {"i_sim_card": 1, "imsi": "123456789012345"}},
    }

    try:
        NSPSEvent.model_validate(payload).to_hubspot_properties()
        assert False, "Should have raised"
    except ValueError as e:
        assert "email is required" in str(e) or "email is required for SIM/Updated" in str(e) or "pb_data.account_info.email" in str(e)
