from smolagents import CodeAgent, LiteLLMModel, ToolCallingAgent

from tools import calculate, list_directory, read_file, write_file

model = LiteLLMModel(
    model_id="ollama_chat/qwen2.5:7b",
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

file_agent = ToolCallingAgent(
    tools=[list_directory, read_file, write_file],
    model=model,
    name="file_agent",
    description=(
        "Filesystem specialist. Lists files in the demo workspace, "
        "reads the contents of text files, and creates new text files "
        "(fails if the target file already exists). "
        "Give it a clear filesystem task; "
        "it does NOT do math — return raw content to the manager."
    ),
    max_steps=5,
)

manager = CodeAgent(
    tools=[],
    model=model,
    managed_agents=[math_agent, file_agent],
    max_steps=4,
)


if __name__ == "__main__":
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
