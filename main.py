from mcp import StdioServerParameters
from smolagents import CodeAgent, LiteLLMModel, ToolCallingAgent, ToolCollection

from tools import calculate, list_directory, read_file, write_file

model = LiteLLMModel(
    model_id="ollama_chat/qwen2.5:14b",
    api_base="http://localhost:11434",
)

math_agent = ToolCallingAgent(
    tools=[calculate],
    model=model,
    name="math_agent",
    description=(
        "Math specialist. Evaluates arithmetic expressions "
        "(addition, subtraction, multiplication, division, powers). "
        "Give it a single expression or a clear numeric question; "
        "it does NOT access the filesystem."
    ),
    max_steps=5,
)

file_agent = CodeAgent(
    tools=[list_directory, read_file, write_file],
    model=model,
    name="file_agent",
    description=(
        "Filesystem specialist. Lists files in the demo workspace, "
        "reads the contents of text files, and creates new text files "
        "(fails if the target file already exists). "
        "It does NOT do math. "
        "If the task involves saving content, you MUST call write_file(name=..., content=...) "
        "BEFORE calling final_answer. Do NOT return the content as the final answer — "
        "your final_answer must be the exact string returned by write_file "
        "(e.g. 'created mandalorian_summary.md (412 chars)'). "
        "When calling write_file, ALWAYS pass the `content` argument as a "
        'Python triple-quoted string, e.g. content=\"\"\"...multi-line text...\"\"\", '
        "so newlines and quotes inside the text do not break the code."
    ),
    max_steps=5,
)

fetch_server = StdioServerParameters(
    command="uvx",
    args=["mcp-server-fetch"],
)


def main() -> None:
    with ToolCollection.from_mcp(fetch_server, trust_remote_code=True) as fetch_tools:
        web_agent = CodeAgent(
            tools=[*fetch_tools.tools],
            model=model,
            name="web_agent",
            description=(
                "Web fetcher (external MCP server). Retrieves a single URL "
                "and returns its contents as text/markdown. "
                "Give it a clear URL; it does NOT do math "
                "or access the local filesystem."
            ),
            max_steps=5,
        )

        manager = CodeAgent(
            tools=[],
            model=model,
            managed_agents=[math_agent, file_agent, web_agent],
            max_steps=6,
        )

        print("Demo agent — scrie o cerere (sau 'exit' pentru iesire)")
        while True:
            try:
                task = input("\n> ").strip()
            except (EOFError, KeyboardInterrupt):
                break
            if task.lower() in {"exit", "quit"}:
                break
            if not task:
                continue
            result = manager.run(task)
            print(f"\n=== RASPUNS FINAL ===\n{result}")


if __name__ == "__main__":
    main()
