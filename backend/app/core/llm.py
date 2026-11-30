"""Provider-agnostic LLM and Embedding Model factory.

Supports 8 designated providers: fake, openai, anthropic, google, azure, mistral, groq, ollama.
Enforces 100% offline isolation when LLM_PROVIDER=fake.
"""

import hashlib
from decimal import Decimal
from typing import Any

from langchain_core.callbacks.manager import (
    AsyncCallbackManagerForLLMRun,
    CallbackManagerForLLMRun,
)
from langchain_core.embeddings import Embeddings
from langchain_core.language_models.chat_models import BaseChatModel
from langchain_core.messages import AIMessage, BaseMessage
from langchain_core.outputs import ChatGeneration, ChatResult
from langchain_core.runnables import Runnable, RunnableConfig
from pydantic import BaseModel, Field, SecretStr, ValidationError

from backend.app.core.config import get_settings

SUPPORTED_PROVIDERS = (
    "fake",
    "openai",
    "anthropic",
    "google",
    "azure",
    "mistral",
    "groq",
    "ollama",
)


def _generate_default_for_type(field_name: str, annotation: Any) -> Any:
    """Generate sensible mock defaults for Pydantic fields based on name and type."""
    name_lower = field_name.lower()
    if name_lower == "intent":
        return "INQUIRY"
    if name_lower == "sentiment":
        return "NEUTRAL"
    if name_lower == "urgency":
        return "MEDIUM"
    if name_lower == "lead_tier":
        return "TIER_1_ENTERPRISE"
    if name_lower == "workflow_status":
        return "COMPLETED"
    if name_lower == "hitl_status":
        return "NONE"
    if name_lower == "draft_subject":
        return "Re: Inquiry"
    if name_lower == "draft_response":
        return "Thank you for reaching out."
    if "score" in name_lower or "confidence" in name_lower:
        return 0.95
    if "acv" in name_lower or "amount" in name_lower:
        return Decimal("35000.00")
    if "count" in name_lower or "headcount" in name_lower:
        return 100
    if "citations" in name_lower:
        return []

    origin = getattr(annotation, "__origin__", None)
    if origin is list or annotation is list:
        return []
    if origin is dict or annotation is dict:
        return {}
    if annotation in (int, float):
        return 0
    if annotation is bool:
        return False
    if annotation is Decimal:
        return Decimal("0.00")
    if annotation is str:
        return f"mock_{field_name}"
    return None


class FakeStructuredOutputRunnable(Runnable):
    """Runnable executing structured output extraction offline without live LLM calls."""

    def __init__(self, model: "FakeChatModel", schema: Any) -> None:
        self.model = model
        self.schema = schema

    def _resolve_output(self) -> Any:
        # Check custom registered canned responses
        schema_key = self.schema
        schema_name = getattr(self.schema, "__name__", str(self.schema))
        if schema_key in self.model.structured_responses:
            return self.model.structured_responses[schema_key]
        if schema_name in self.model.structured_responses:
            return self.model.structured_responses[schema_name]

        # Construct Pydantic model instance if schema is BaseModel subclass
        if isinstance(self.schema, type) and issubclass(self.schema, BaseModel):
            kwargs: dict[str, Any] = {}
            for name, field in self.schema.model_fields.items():
                if (
                    field.is_required()
                    and field.default in (None, ...)
                    and field.default_factory is None
                ):
                    kwargs[name] = _generate_default_for_type(name, field.annotation)
                elif field.default in ("", 0, 0.0):
                    val = _generate_default_for_type(name, field.annotation)
                    if val not in (None, "", 0, 0.0):
                        kwargs[name] = val
            try:
                return self.schema(**kwargs)
            except (ValueError, TypeError, ValidationError):
                return self.schema.model_construct(**kwargs)

        if isinstance(self.schema, dict):
            return {}

        return self.schema()

    def invoke(
        self, input: Any, config: RunnableConfig | None = None, **kwargs: Any
    ) -> Any:
        return self._resolve_output()

    async def ainvoke(
        self, input: Any, config: RunnableConfig | None = None, **kwargs: Any
    ) -> Any:
        return self._resolve_output()


class FakeChatModel(BaseChatModel):
    """Deterministic offline chat model for offline testing and verification."""

    model_name: str = "fake-model"
    fixed_response: str | None = None
    responses: list[str] = Field(default_factory=list)
    structured_responses: dict[Any, Any] = Field(default_factory=dict)

    def register_structured_response(self, schema: type[Any], response: Any) -> None:
        """Register a canned structured response instance for a specific schema type."""
        self.structured_responses[schema] = response
        schema_name = getattr(schema, "__name__", str(schema))
        self.structured_responses[schema_name] = response

    def with_structured_output(self, schema: Any, **kwargs: Any) -> Runnable:
        """Return a runnable that parses model output into the specified schema (N1, N2)."""
        return FakeStructuredOutputRunnable(model=self, schema=schema)

    def _generate(
        self,
        messages: list[BaseMessage],
        stop: list[str] | None = None,
        run_manager: CallbackManagerForLLMRun | None = None,
        **kwargs: Any,
    ) -> ChatResult:
        if self.fixed_response:
            content = self.fixed_response
        elif self.responses:
            content = self.responses.pop(0)
        else:
            # Deterministic response based on message content
            last_msg = messages[-1].content if messages else "empty"
            content = f"[Offline Fake LLM] Processed: {str(last_msg)[:60]}"

        message = AIMessage(content=content)
        generation = ChatGeneration(message=message)
        return ChatResult(generations=[generation])

    async def _agenerate(
        self,
        messages: list[BaseMessage],
        stop: list[str] | None = None,
        run_manager: AsyncCallbackManagerForLLMRun | None = None,
        **kwargs: Any,
    ) -> ChatResult:
        return self._generate(messages=messages, stop=stop, **kwargs)

    @property
    def _llm_type(self) -> str:
        return "fake-chat-model"


class FakeEmbeddings(Embeddings):
    """Deterministic offline embeddings generator for offline testing and verification."""

    def __init__(self, dimensions: int = 1536):
        self.dimensions = dimensions

    def _generate_vector(self, text: str) -> list[float]:
        """Generate a deterministic normalized vector from SHA-256 hash."""
        seed = int(hashlib.sha256(text.encode("utf-8")).hexdigest(), 16)
        vec: list[float] = []
        for i in range(self.dimensions):
            val = ((seed + i * 31) % 1000) / 1000.0
            vec.append(round(val, 6))
        return vec

    def embed_documents(self, texts: list[str]) -> list[list[float]]:
        return [self._generate_vector(t) for t in texts]

    def embed_query(self, text: str) -> list[float]:
        return self._generate_vector(text)


def get_llm(
    provider: str | None = None,
    model: str | None = None,
    **kwargs: Any,
) -> BaseChatModel:
    """Factory creating an LLM client instance for any of the 8 supported providers.

    When provider='fake' (or LLM_PROVIDER=fake in settings), returns FakeChatModel
    with zero network dependencies.
    """
    settings = get_settings()
    active_provider = (provider or settings.LLM_PROVIDER).strip().lower()

    if active_provider not in SUPPORTED_PROVIDERS:
        raise ValueError(
            f"Unsupported LLM provider: {active_provider}. "
            f"Must be one of {SUPPORTED_PROVIDERS}"
        )

    if active_provider == "fake":
        return FakeChatModel(
            model_name=model or settings.LLM_MODEL,
            **kwargs,
        )

    if active_provider == "openai":
        api_key = kwargs.pop("api_key", None) or settings.OPENAI_API_KEY
        if not api_key:
            raise ValueError(
                "OpenAI API key is required. Set OPENAI_API_KEY in environment or settings."
            )
        from langchain_openai import ChatOpenAI

        return ChatOpenAI(
            model=model or settings.LLM_MODEL,
            api_key=SecretStr(api_key) if isinstance(api_key, str) else api_key,
            **kwargs,
        )

    if active_provider == "anthropic":
        api_key = kwargs.pop("api_key", None) or settings.ANTHROPIC_API_KEY
        if not api_key:
            raise ValueError(
                "Anthropic API key is required. Set ANTHROPIC_API_KEY in environment or settings."
            )
        try:
            from langchain_anthropic import (  # type: ignore[import-not-found,import-untyped]
                ChatAnthropic,
            )

            return ChatAnthropic(
                model=model or settings.LLM_MODEL,
                api_key=SecretStr(api_key) if isinstance(api_key, str) else api_key,
                **kwargs,
            )
        except ImportError:
            raise ValueError(
                "langchain-anthropic package is required for anthropic provider."
            )

    if active_provider == "google":
        api_key = kwargs.pop("api_key", None) or settings.GOOGLE_API_KEY
        if not api_key:
            raise ValueError(
                "Google API key is required. Set GOOGLE_API_KEY in environment or settings."
            )
        from langchain_google_genai import (  # type: ignore[import-untyped]
            ChatGoogleGenerativeAI,
        )

        return ChatGoogleGenerativeAI(
            model=model or settings.LLM_MODEL,
            google_api_key=SecretStr(api_key) if isinstance(api_key, str) else api_key,
            **kwargs,
        )

    if active_provider == "azure":
        api_key = kwargs.pop("api_key", None) or settings.AZURE_OPENAI_API_KEY
        endpoint = kwargs.pop("azure_endpoint", None) or settings.AZURE_OPENAI_ENDPOINT
        if not api_key or not endpoint:
            raise ValueError("Azure OpenAI API key and endpoint are required.")
        from langchain_openai import AzureChatOpenAI

        return AzureChatOpenAI(
            azure_endpoint=endpoint,
            api_key=SecretStr(api_key) if isinstance(api_key, str) else api_key,
            api_version=kwargs.pop("api_version", settings.AZURE_OPENAI_API_VERSION),
            azure_deployment=model or settings.LLM_MODEL,
            **kwargs,
        )

    if active_provider == "mistral":
        api_key = kwargs.pop("api_key", None) or settings.MISTRAL_API_KEY
        if not api_key:
            raise ValueError(
                "Mistral API key is required. Set MISTRAL_API_KEY in environment or settings."
            )
        try:
            from langchain_mistralai import (  # type: ignore[import-not-found,import-untyped]
                ChatMistralAI,
            )

            return ChatMistralAI(
                model=model or settings.LLM_MODEL,
                api_key=SecretStr(api_key) if isinstance(api_key, str) else api_key,
                **kwargs,
            )
        except ImportError:
            raise ValueError(
                "langchain-mistralai package is required for mistral provider."
            )

    if active_provider == "groq":
        api_key = kwargs.pop("api_key", None) or settings.GROQ_API_KEY
        if not api_key:
            raise ValueError(
                "Groq API key is required. Set GROQ_API_KEY in environment or settings."
            )
        from langchain_groq import ChatGroq

        return ChatGroq(  # type: ignore[call-arg]
            model=model or settings.LLM_MODEL,
            groq_api_key=SecretStr(api_key) if isinstance(api_key, str) else api_key,
            **kwargs,
        )

    if active_provider == "ollama":
        base_url = kwargs.pop("base_url", None) or settings.OLLAMA_BASE_URL
        from langchain_ollama import ChatOllama

        return ChatOllama(
            model=model or settings.LLM_MODEL,
            base_url=base_url,
            **kwargs,
        )

    raise ValueError(f"Provider {active_provider} initialization failed.")


def get_embedding_model(
    provider: str | None = None,
    model: str | None = None,
    **kwargs: Any,
) -> Embeddings:
    """Factory creating an Embedding model instance for any of the 8 supported providers.

    When provider='fake' (or EMBEDDING_PROVIDER=fake in settings), returns FakeEmbeddings
    with zero network dependencies.
    """
    settings = get_settings()
    active_provider = (provider or settings.EMBEDDING_PROVIDER).strip().lower()

    if active_provider not in SUPPORTED_PROVIDERS:
        raise ValueError(
            f"Unsupported embedding provider: {active_provider}. "
            f"Must be one of {SUPPORTED_PROVIDERS}"
        )

    if active_provider == "fake":
        return FakeEmbeddings(**kwargs)

    if active_provider == "openai":
        api_key = kwargs.pop("api_key", None) or settings.OPENAI_API_KEY
        if not api_key:
            raise ValueError(
                "OpenAI API key is required. Set OPENAI_API_KEY in environment or settings."
            )
        from langchain_openai import OpenAIEmbeddings

        return OpenAIEmbeddings(
            model=model or settings.EMBEDDING_MODEL,
            api_key=SecretStr(api_key) if isinstance(api_key, str) else api_key,
            **kwargs,
        )

    if active_provider == "google":
        api_key = kwargs.pop("api_key", None) or settings.GOOGLE_API_KEY
        if not api_key:
            raise ValueError(
                "Google API key is required. Set GOOGLE_API_KEY in environment or settings."
            )
        from langchain_google_genai import (  # type: ignore[import-untyped]
            GoogleGenerativeAIEmbeddings,
        )

        return GoogleGenerativeAIEmbeddings(  # type: ignore[call-arg]
            model=model or settings.EMBEDDING_MODEL,
            google_api_key=SecretStr(api_key) if isinstance(api_key, str) else api_key,
            **kwargs,
        )

    if active_provider == "azure":
        api_key = kwargs.pop("api_key", None) or settings.AZURE_OPENAI_API_KEY
        endpoint = kwargs.pop("azure_endpoint", None) or settings.AZURE_OPENAI_ENDPOINT
        if not api_key or not endpoint:
            raise ValueError("Azure OpenAI credentials required for embeddings.")
        from langchain_openai import AzureOpenAIEmbeddings

        return AzureOpenAIEmbeddings(
            azure_endpoint=endpoint,
            api_key=SecretStr(api_key) if isinstance(api_key, str) else api_key,
            api_version=kwargs.pop("api_version", settings.AZURE_OPENAI_API_VERSION),
            azure_deployment=model or settings.EMBEDDING_MODEL,
            **kwargs,
        )

    if active_provider == "ollama":
        base_url = kwargs.pop("base_url", None) or settings.OLLAMA_BASE_URL
        from langchain_ollama import OllamaEmbeddings

        return OllamaEmbeddings(
            model=model or settings.EMBEDDING_MODEL,
            base_url=base_url,
            **kwargs,
        )

    # For other providers, return fake or handle gracefully
    raise ValueError(
        f"Embedding provider '{active_provider}' is not configured for direct embedding extraction."
    )
