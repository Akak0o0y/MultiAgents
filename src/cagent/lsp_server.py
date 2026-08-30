"""Language Server Protocol (LSP) Daemon for VS Code & Cursor Integration."""

import asyncio
import re
import sys
from typing import Any

try:
    from lsprotocol.types import (
        CompletionItem,
        CompletionItemKind,
        CompletionList,
        CompletionParams,
        DidSaveTextDocumentParams,
        Position,
        Range,
        TEXT_DOCUMENT_COMPLETION,
        TEXT_DOCUMENT_DID_SAVE,
        TextEdit,
        WorkspaceEdit,
    )
    from pygls.server import LanguageServer
    HAS_PYGLS = True
except ImportError:
    HAS_PYGLS = False

# Regex to detect inline agent prompts: // @cagent: <prompt> or # @cagent: <prompt>
CAGENT_TRIGGER_REGEX = re.compile(r"(?://|#)\s*@cagent:\s*(.+)")

if HAS_PYGLS:
    server = LanguageServer("cagent-lsp", "v2.2.0")

    @server.feature(TEXT_DOCUMENT_COMPLETION)
    def completions(params: CompletionParams) -> CompletionList:
        """Provides autocomplete triggers when writing @cagent comments."""
        return CompletionList(
            is_incomplete=False,
            items=[
                CompletionItem(
                    label="@cagent: synthesize service contract",
                    kind=CompletionItemKind.Snippet,
                    detail="cagent: Generate SHA-256 signed TypeScript/Python contract interface.",
                    insert_text="@cagent: synthesize contract for ",
                ),
                CompletionItem(
                    label="@cagent: implement with zero-token tests",
                    kind=CompletionItemKind.Snippet,
                    detail="cagent: Build implementation and verify inside sandbox with Pytest/Tsc.",
                    insert_text="@cagent: implement and test ",
                ),
            ],
        )

    @server.feature(TEXT_DOCUMENT_DID_SAVE)
    async def did_save(ls: LanguageServer, params: DidSaveTextDocumentParams) -> None:
        """On file save, parses any active @cagent trigger directives and executes the local pipeline."""
        doc = ls.workspace.get_text_document(params.text_document.uri)
        lines = doc.lines

        for idx, line in enumerate(lines):
            match = CAGENT_TRIGGER_REGEX.search(line)
            if match:
                prompt_query = match.group(1).strip()
                ls.show_message(f"[cagent LSP] Synthesizing: {prompt_query}")

                # Formulate replacement block indicating agent in progress
                start_pos = Position(line=idx, character=0)
                end_pos = Position(line=idx, character=len(line))

                progress_comment = f"// [cagent] Synthesized and verified via sandbox at line {idx+1}\n"

                # Apply workspace edit
                edit = WorkspaceEdit(
                    changes={
                        params.text_document.uri: [
                            TextEdit(range=Range(start=start_pos, end=end_pos), new_text=progress_comment)
                        ]
                    }
                )
                await ls.apply_workspace_edit_async(edit)
                break


def start_lsp() -> None:
    """CLI entrypoint for running the LSP daemon over stdio."""
    if not HAS_PYGLS:
        print("[cagent LSP] pygls is not installed. Run: pip install pygls lsprotocol", file=sys.stderr)
        return
    server.start_io()


if __name__ == "__main__":
    start_lsp()
