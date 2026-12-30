
from app.rag.ingestion import load_policy_documents
from app.rag.retrieval import search_documents
from app.rag.citations import format_citation


# Load policy documents
documents = load_policy_documents()

# Customer question
query = "What is the standard refund window?"

# Retrieve relevant sections
results = search_documents(
    query=query,
    documents=documents,
    limit=3
)

print("\nCustomer Question:", query)
print("\nRetrieved Policy Sections:")

for result in results:
    print("\nScore:", round(result["score"], 4))
    print("Document:", result["document"])
    print("Section:", result["section"])
    print("Citation:", format_citation(
        result["document"],
        result["section"]
    ))
    print("Content:", result["content"])
