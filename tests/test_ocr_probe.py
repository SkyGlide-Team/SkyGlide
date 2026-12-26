from skyglide.ocr_probe import match_label


def label(y):
    return {"words": [
        {"text": "New", "x": 10, "y": y, "w": 20, "h": 10},
        {"text": "folder", "x": 40, "y": y, "w": 30, "h": 10},
    ]}


def test_ocr_matches_exact_label_and_centers_on_text():
    assert match_label([label(5)], " new  Folder ") == {
        "status": "candidate", "matches": 1, "image_point": [40, 10],
    }


def test_ocr_abstains_on_duplicate_or_absent_label():
    result = match_label([label(5), label(30)], "New folder")
    assert result == {"status": "ambiguous", "matches": 2, "image_point": None}
    assert match_label([label(5)], "Folder")["status"] == "not_found"
