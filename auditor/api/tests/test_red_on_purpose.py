def test_red_on_purpose(evaluate):
    print("this must not be in the public log")
    evaluate()
    assert "the auditor" == "broken"
