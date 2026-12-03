from pathlib import Path

from researcher import research_topic
from ai_summarizer import summarize_research
from brief_generator import generate_brief


def main():
    topic = input("Enter your research topic: ").strip()

    if not topic:
        print("Please enter a research topic.")
        return

    print("\nResearching topic...")
    research_results = research_topic(topic)

    print("\nGenerating AI analysis...")
    summary = summarize_research(topic, research_results)

    output_path = Path("output") / "research_brief.pdf"
    generate_brief(topic, summary, output_path)

    print(f"\nResearch brief generated successfully: {output_path.resolve()}")


if __name__ == "__main__":
    main()