import fitz

doc = fitz.open("collabhive_catalog.pdf")
text = ""
for i, page in enumerate(doc):
    text += f"--- Page {i+1} ---\n"
    text += page.get_text() + "\n"

print(text)
