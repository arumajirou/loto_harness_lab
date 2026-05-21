# アーキテクチャ

```mermaid
flowchart TD
  User --> CLI
  CLI --> Orchestrator
  Orchestrator --> ContextBuilder
  Orchestrator --> SafetyGate
  Orchestrator --> TestRunner
  Orchestrator --> OllamaRunner
  Orchestrator --> Reports
  TestRunner --> TargetProject[loto_forecast_project]
  OllamaRunner --> Ollama[Ollama API]
  Reports --> Runs[runs/logs/reports]
```
