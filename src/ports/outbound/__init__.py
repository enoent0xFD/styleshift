# Outbound Ports (Repository Interfaces, External Service Interfaces)
# Interfaces that define what the domain needs from external systems

from src.ports.outbound.ai_provider import AIProviderPort, GenerationResult
from src.ports.outbound.logger import LoggerPort, LogLevel
from src.ports.outbound.repository import RepositoryPort
from src.ports.outbound.storage import StoragePort

__all__ = [
    "AIProviderPort",
    "GenerationResult",
    "LoggerPort",
    "LogLevel",
    "RepositoryPort",
    "StoragePort",
]
