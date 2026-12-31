import json
from psych_defgen.llm_provider import generate_llm_response

def select_definition_with_llm(
    term,
    retrieved_items,
    provider="ollama",
    model="qwen2.5:7b",
    api_key=None,
    base_url=None,
):
    """
    Identify an original definition in retrieved evidence.
    Do not generate or rewrite definitions.
    """

    passages = []
    passage_sources = []
    seen = set()

    for item in retrieved_items:
        text = (
            item.get("text")
            or item.get("context_text")
            or ""
        ).strip()

        if not text:
            continue

        evidence_key = (
            text,
            item.get("pmid"),
            item.get("pmcid"),
            item.get("title"),
        )

        if evidence_key in seen:
            continue

        seen.add(evidence_key)
        passages.append(text)
        passage_sources.append(item)

    if not passages:
        return None, None, None

    numbered_passages = "\n\n".join(
        f"Evidence {i + 1}:\n{text}"
        for i, text in enumerate(passages)
    )

    prompt = f"""
You are identifying definitions of psychological constructs from scientific literature.

Target construct: {term}

TASK:
Identify whether any evidence passage contains a definition
of the target construct.

RULES:
1. Use only the supplied evidence.
2. Do not generate, summarize, or rewrite a definition.
3. Return the original wording exactly as it appears.
4. A definition explains what the target construct is.
5. Do not confuse definitions with causes, associations,
   measurements, consequences, or study findings.
6. The construct may appear anywhere in a sentence.
7. If introductory text appears before the construct,
   return the text beginning with the construct.
8. Preserve author citations and explanatory phrases.
9. Prefer a direct definition over a contextual description.
10. If no suitable definition exists, return null.

Return valid JSON only:

{{
    "definition": "exact original text or null"
}}

EVIDENCE:
{numbered_passages}
"""

  
    response = generate_llm_response(
        prompt=[{"role": "user", "content": prompt}],
        provider=provider,
        model=model,
        api_key=api_key,
        base_url=base_url,
        json_mode=True,
        return_usage=True,
    )

    usage = response["usage"]

    try:
        result = json.loads(response["text"])
        definition = result.get("definition")

        if not isinstance(definition, str) or not definition.strip():
            return None, None, usage

        definition = definition.strip()

        # Verify the definition and preserve its source.
        for passage, source in zip(passages, passage_sources):
            if definition in passage:
                return definition, source, usage

    except (json.JSONDecodeError, KeyError, TypeError):
        pass

    return None, None, usage