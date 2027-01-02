from llmware.prompts import QualityCheck


def check_numbers(response, *sources):
    evidence = ""
    metadata = []
    for page_num, (source_name, text) in enumerate(sources, start=1):
        start = len(evidence)
        evidence += text + "\n"
        metadata.append({"evidence_start_char": start, "evidence_stop_char": len(evidence),
                         "source_name": source_name, "page_num": page_num})

    facts = QualityCheck().fact_checker_numbers(
        {"llm_response": response, "evidence": evidence, "evidence_metadata": metadata})

    return [(fact["fact"], fact["status"], fact["source"], fact["page_num"]) for fact in facts]


def test_confirmed_number_reports_the_source_it_was_found_in():
    facts = check_numbers("The rent is $2,000 and the deposit is $750.",
                          ("report.txt", "Revenue was $500 this year."),
                          ("lease.txt", "The rent is $2,000 per month."),
                          ("terms.txt", "The deposit is $750 on signing."))

    assert facts == [("2000", "Confirmed", "lease.txt", 2), ("750", "Confirmed", "terms.txt", 3)]


def test_number_at_the_end_of_a_line_is_confirmed():
    facts = check_numbers("Rent: $2,000\nDeposit: $750\nLate fee: 5",
                          ("lease.txt", "Discount: 10 %\nLate fee: 5\nDeposit: $750\nRent: $2,000"))

    assert [fact[1] for fact in facts] == ["Confirmed"] * 3
