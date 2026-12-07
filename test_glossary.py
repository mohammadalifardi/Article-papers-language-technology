
from glossary import add_term, get_terms, list_terms, remove_term

# Add a sample approved term
add_term(
    "machine learning",
    "یادگیری ماشین",
    "English",
    "Persian",
)

# Check that the term is available to the translator
terms = get_terms("English", "Persian")
assert terms.get("machine learning") == "یادگیری ماشین"

# List glossary records
records = list_terms("English", "Persian")
assert any(
    row["source_term"] == "machine learning"
    for row in records
)

print("Glossary lookup passed.")
print("Approved terms:", terms)

# Test deletion using the database ID
sample = next(
    row for row in records
    if row["source_term"] == "machine learning"
)
assert remove_term(sample["id"])

print("Glossary deletion passed.")
print("GLOSSARY TEST PASSED")
