# Architecture

```mermaid
flowchart LR
    Client["Local MCP client"] <-->|"JSON-RPC over stdio"| MCP["MCP server and tool registration"]
    MCP --> Inputs["Pydantic argument validation"]
    Inputs --> REST["Shared HunterClient / HTTPX"]
    Env["Environment or project .env"] --> Settings["Startup settings"]
    Settings -->|"X-API-KEY stays in the HTTPS header"| REST
    REST -->|"HTTPS request"| Hunter["Hunter REST API v2"]
    Hunter --> REST
    REST --> Parse["Typed response parsing and result mapping"]
    Parse --> Output["Structured MCP result"]
    REST --> Error["Safe HunterError translation"]
    Parse --> Error
    Error --> MCP
    Output --> MCP
    REST -->|"Endpoint, outcome, duration"| Logs["stderr diagnostics"]
```

The MCP client receives tool data and safe errors. The credential crosses the HTTPS boundary only in the Hunter authentication header. Tests inject an HTTPX MockTransport into the same server factory.

## Request sequence

```mermaid
sequenceDiagram
    participant C as MCP client
    participant M as MCP server
    participant H as HunterClient
    participant A as Hunter REST API
    C->>M: initialize and tools/list
    M-->>C: Capabilities and tool schemas
    C->>M: tools/call
    M->>M: Validate and normalize arguments
    alt Invalid arguments
        M-->>C: Validation error
    else Valid arguments
        M->>H: Typed request
        H->>A: HTTPS GET with X-API-KEY
        A-->>H: HTTP status and payload
        alt Success or pending verification
            H->>H: Parse payload or construct pending result
            H-->>M: Typed result
            M-->>C: structuredContent and text
        else HTTP, transport, or payload failure
            H-->>M: Safe HunterError
            M-->>C: Tool error result
        end
    end
```
