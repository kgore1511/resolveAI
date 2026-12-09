from pathlib import Path
from langchain_community.document_loaders import TextLoader
from langchain_text_splitters import RecursiveCharacterTextSplitter


def load_and_split_document(
    directory: str = "data/policies",
):
    documents = []
    for file_path in Path(directory).glob("*.md"):
        loader = TextLoader(str(file_path))
        document = loader.load()
        documents.extend(document)

        splitter = RecursiveCharacterTextSplitter(
            chunk_size=700,
            chunk_overlap=100,
        )
    return splitter.split_documents(documents)
