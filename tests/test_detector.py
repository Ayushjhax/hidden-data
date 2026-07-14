from hunter.detector import detect_hidden_items


def test_detects_nested_hidden_boolean_and_status_fields():
    results = [
        {
            "endpoint": "https://api.example.com/sessions",
            "variant": "original",
            "data": {
                "sessions": [
                    {
                        "id": "s1",
                        "title": "Secret central bank keynote",
                        "metadata": {"status": "Draft", "showOnAgenda": "false"},
                    },
                    {"id": "s2", "title": "Published talk", "visible": True},
                ],
            },
        }
    ]

    flagged = detect_hidden_items(results)

    assert len(flagged) == 1
    assert flagged[0]["id"] == "s1"
    assert flagged[0]["hidden_fields"] == {
        "metadata.status": "Draft",
        "metadata.showOnAgenda": "false",
    }


def test_detector_ignores_non_boolean_numeric_flags():
    results = [
        {
            "endpoint": "https://api.example.com/sessions",
            "data": [{"id": "s1", "title": "Numeric visibility", "visible": 0}],
        }
    ]

    assert detect_hidden_items(results) == []


def test_detector_dedupes_per_endpoint_id_and_title():
    results = [
        {
            "endpoint": "https://api.example.com/a",
            "data": [{"id": "same", "title": "Hidden", "hidden": True}],
        },
        {
            "endpoint": "https://api.example.com/a",
            "data": [{"id": "same", "title": "Hidden", "isHidden": True}],
        },
        {
            "endpoint": "https://api.example.com/b",
            "data": [{"id": "same", "title": "Hidden", "hidden": True}],
        },
    ]

    flagged = detect_hidden_items(results)

    assert len(flagged) == 2
