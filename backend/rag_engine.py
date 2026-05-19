from langchain_text_splitters import RecursiveCharacterTextSplitter
from langchain_community.vectorstores import Chroma
from langchain_community.embeddings import HuggingFaceEmbeddings
from langchain_community.llms import Ollama
from langchain_core.prompts import ChatPromptTemplate
from langchain_core.documents import Document
from langchain_core.runnables import RunnablePassthrough
from langchain_core.output_parsers import StrOutputParser

class RAGSystem:
    def __init__(self, vectorstore, retriever, qa_chain):
        self.vectorstore = vectorstore
        self.retriever = retriever
        self.qa_chain = qa_chain

def format_docs(docs):
    return "\n\n".join(doc.page_content for doc in docs)

def initialize_rag(text):
    print("Initializing RAG system...")
    
    # 1. Split Text
    text_splitter = RecursiveCharacterTextSplitter(chunk_size=1000, chunk_overlap=200)
    chunks = text_splitter.split_text(text)
    documents = [Document(page_content=chunk) for chunk in chunks]
    
    print(f"Split text into {len(documents)} chunks.")

    # 2. Embeddings (Local HuggingFace model is usually fast and reliable for embeddings)
    print("Loading embedding model...")
    embeddings = HuggingFaceEmbeddings(model_name="all-MiniLM-L6-v2")

    # 3. Vector Store (In-memory for this demo)
    print("Creating vector store...")
    vectorstore = Chroma.from_documents(documents, embeddings)
    retriever = vectorstore.as_retriever(search_kwargs={"k": 3})

    # 4. LLM (Ollama)
    print("Initializing Ollama Llama3 model...")
    llm = Ollama(model="llama3:8b")

    # 5. Prompt Template
    system_prompt = (
        "You are an assistant for question-answering tasks. "
        "Use the following pieces of retrieved context to answer the question. "
        "If you don't know the answer, say that you don't know. "
        "Keep the answer concise and strictly based on the context.\n\n"
        "Context: {context}"
    )
    
    prompt = ChatPromptTemplate.from_messages([
        ("system", system_prompt),
        ("human", "{input}"),
    ])

    # 6. LCEL Chain
    rag_chain = (
        {"context": retriever | format_docs, "input": RunnablePassthrough()}
        | prompt
        | llm
        | StrOutputParser()
    )
    
    print("RAG system ready!")
    return RAGSystem(vectorstore, retriever, rag_chain)

def chat_with_rag(rag_system, query):
    if not rag_system:
        raise ValueError("RAG system is not initialized.")
        
    print(f"Answering query: {query}")
    # Using LCEL invoke method
    response = rag_system.qa_chain.invoke(query)
    return response
