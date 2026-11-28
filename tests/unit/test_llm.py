"""Unit tests for the 8-provider LLM and Embedding Model factory."""

import pytest
from langchain_core.messages import AIMessage, HumanMessage

from backend.app.core.llm import (
    SUPPORTED_PROVIDERS,
    FakeChatModel,
    FakeEmbeddings,
    get_embedding_model,
    get_llm,
)


def test_supported_providers_list():
    """Verify exactly 8 designated providers are supported."""
    assert len(SUPPORTED_PROVIDERS) == 8
    expected = {
        "fake",
        "openai",
        "anthropic",
        "google",
        "azure",
        "mistral",
        "groq",
        "ollama",
    }
    assert set(SUPPORTED_PROVIDERS) == expected


def test_fake_llm_offline_execution():
    """Verify fake LLM executes completely offline without external network or API keys."""
    llm = get_llm(provider="fake")
    assert isinstance(llm, FakeChatModel)

    response = llm.invoke([HumanMessage(content="Hello TechOps Corp")])
    assert isinstance(response, AIMessage)
    assert len(response.content) > 0


@pytest.mark.asyncio
async def test_fake_llm_async_and_custom_responses():
    """Verify fake LLM async execution, fixed response, and queued responses."""
    # Fixed response
    llm_fixed = FakeChatModel(fixed_response="Deterministic output")
    resp_fixed = await llm_fixed.ainvoke([HumanMessage(content="test")])
    assert resp_fixed.content == "Deterministic output"

    # Queued responses
    llm_queued = FakeChatModel(responses=["First response", "Second response"])
    r1 = await llm_queued.ainvoke([HumanMessage(content="1")])
    r2 = await llm_queued.ainvoke([HumanMessage(content="2")])
    assert r1.content == "First response"
    assert r2.content == "Second response"


def test_fake_embeddings_offline_execution():
    """Verify fake embeddings produce valid deterministic vectors offline."""
    embeddings = get_embedding_model(provider="fake")
    assert isinstance(embeddings, FakeEmbeddings)

    query_vec = embeddings.embed_query("SOC-2 compliance inquiry")
    assert isinstance(query_vec, list)
    assert len(query_vec) == 1536
    assert all(isinstance(x, float) for x in query_vec)

    docs_vec = embeddings.embed_documents(["Okta SCIM doc", "Rate card"])
    assert len(docs_vec) == 2
    assert len(docs_vec[0]) == 1536


def test_unsupported_provider_raises_error():
    """Verify requesting an unsupported provider raises ValueError."""
    with pytest.raises(ValueError, match="Unsupported LLM provider: unknown_provider"):
        get_llm(provider="unknown_provider")

    with pytest.raises(
        ValueError, match="Unsupported embedding provider: unknown_provider"
    ):
        get_embedding_model(provider="unknown_provider")


def test_live_providers_fail_safely_when_unconfigured(monkeypatch):
    """Verify live providers fail safely with actionable errors when credentials are not configured."""
    monkeypatch.delenv("OPENAI_API_KEY", raising=False)
    with pytest.raises(ValueError, match="OpenAI API key is required"):
        get_llm(provider="openai", api_key=None)

    monkeypatch.delenv("ANTHROPIC_API_KEY", raising=False)
    with pytest.raises(ValueError, match="Anthropic API key is required"):
        get_llm(provider="anthropic", api_key=None)

    monkeypatch.delenv("GOOGLE_API_KEY", raising=False)
    with pytest.raises(ValueError, match="Google API key is required"):
        get_llm(provider="google", api_key=None)

    monkeypatch.delenv("MISTRAL_API_KEY", raising=False)
    with pytest.raises(ValueError, match="Mistral API key is required"):
        get_llm(provider="mistral", api_key=None)

    monkeypatch.delenv("GROQ_API_KEY", raising=False)
    with pytest.raises(ValueError, match="Groq API key is required"):
        get_llm(provider="groq", api_key=None)

    with pytest.raises(
        ValueError, match="Azure OpenAI API key and endpoint are required"
    ):
        get_llm(provider="azure", api_key=None, azure_endpoint=None)

    # Embedding live provider missing credentials
    with pytest.raises(ValueError, match="OpenAI API key is required"):
        get_embedding_model(provider="openai", api_key=None)

    with pytest.raises(ValueError, match="Google API key is required"):
        get_embedding_model(provider="google", api_key=None)

    with pytest.raises(ValueError, match="Azure OpenAI credentials required"):
        get_embedding_model(provider="azure", api_key=None, azure_endpoint=None)


def test_live_providers_initialization_with_credentials():
    """Verify providers instantiate successfully with mock/provided credentials."""
    # OpenAI Chat
    llm_openai = get_llm(
        provider="openai", api_key="sk-mock-key-for-testing", model="gpt-4o"
    )
    assert llm_openai.model_name == "gpt-4o"

    # Groq Chat
    llm_groq = get_llm(
        provider="groq", api_key="gsk_mock_groq_key", model="llama-3.3-70b-versatile"
    )
    assert llm_groq.model_name == "llama-3.3-70b-versatile"

    # Ollama Chat
    llm_ollama = get_llm(
        provider="ollama", model="llama3:latest", base_url="http://localhost:11434"
    )
    assert llm_ollama.model == "llama3:latest"

    # OpenAI Embeddings
    emb_openai = get_embedding_model(
        provider="openai",
        api_key="sk-mock-key-for-testing",
        model="text-embedding-3-small",
    )
    assert emb_openai.model == "text-embedding-3-small"

    # Ollama Embeddings
    emb_ollama = get_embedding_model(
        provider="ollama", model="nomic-embed-text", base_url="http://localhost:11434"
    )
    assert emb_ollama.model == "nomic-embed-text"
