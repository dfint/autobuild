from pathlib import Path

import typer

from automation.models import Config, Context, LanguageInfo, SourceInfo
from automation.process import process

app = typer.Typer()


@app.command()
def main(  # noqa: PLR0913
    working_directory: Path,
    language_name: str,
    language_code: str,
    encoding: str,
    project: str = "dwarf-fortress-steam",
    *,
    preserve_spaces: bool = False,
) -> None:
    context = Context(
        config=Config(source=SourceInfo(project=project), languages=[]),
        working_directory=working_directory,
    )

    language_info = LanguageInfo(
        name=language_name,
        code=language_code,
        encoding=encoding,
        preserve_spaces=preserve_spaces,
    )
    process(language_info, context)


if __name__ == "__main__":
    app()
