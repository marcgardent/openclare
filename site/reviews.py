#!/usr/bin/env python3
"""When an AI last edited each page of the site, and when Marc Gardent last
reviewed it.

The pages of the site are written by AI and reviewed by Marc Gardent. Every
page carries both dates under its title, as two badges like those at the
top of a README, each with its avatar (a robot for the AI):

- edited by AI: the date of the last commit that changed one of the page's
  sources, read from git, so that it cannot be forgotten;
- reviewed: the date site/reviews.toml gives the page, in one language. Only
  Marc Gardent says a page is reviewed: an AI adds or moves a date there when
  he says so, never on its own.

A page whose sources changed after its last review is to review: the date of
its review turns from teal to the hot colour. A page never reviewed has only
the badge of the AI, in red.

    python3 site/reviews.py                 the pages to review
    python3 site/reviews.py --all           every page, with its two dates
    python3 site/reviews.py --mark grease/fr [grease/en ...] [--date 2026-12-17]
                                            record Marc Gardent's review (today by default)

A page is named by its key and language, as in site/reviews.toml: grease/fr,
models/blob/en, index/en. Listing the pages builds the site into a temporary
folder, as site/build.py does, to learn which sources make each page.
"""

import argparse
import datetime
import html
import re
import subprocess
import tempfile
import tomllib
from pathlib import Path

SITE = Path(__file__).resolve().parent
ROOT = SITE.parent
REVIEWS = SITE / "reviews.toml"
REVIEWER = "Marc Gardent"

MONTHS = {
    "en": ("January", "February", "March", "April", "May", "June", "July", "August", "September", "October", "November", "December"),
    "fr": ("janvier", "février", "mars", "avril", "mai", "juin", "juillet", "août", "septembre", "octobre", "novembre", "décembre"),
}
WORDS = {
    "en": {
        "edited": "Edited by AI",
        "reviewed": f"Reviewed & corrected by {REVIEWER}",
    },
    "fr": {
        "edited": "Édité par IA",
        "reviewed": f"Relu & corrigé par {REVIEWER}",
    },
}
# The box of the home page that says who writes the site and what the badges mean.
EXPLANATION = {
    "en": (
        "Who writes this site",
        "This site and its documentation are written by an AI, from the code and the measurements of the "
        f"repository. {REVIEWER}, the author of openclare, reviews and corrects them page by page.",
        "Each page says so under its title. <em>Edited by AI</em> gives the day of the AI's last change, "
        f"<em>Reviewed &amp; corrected by {REVIEWER}</em> the day of his last review. A review date in orange: "
        "the page changed since. The AI's date in red, with no review badge: the page is not reviewed yet.",
    ),
    "fr": (
        "Qui écrit ce site",
        "Ce site et sa documentation sont rédigés par une IA, à partir du code et des mesures du dépôt. "
        f"{REVIEWER}, l'auteur d'openclare, les relit et les corrige page par page.",
        "Chaque page le dit sous son titre. <em>Édité par IA</em> donne le jour de la dernière modification "
        f"de l'IA, <em>Relu &amp; corrigé par {REVIEWER}</em> celui de sa dernière relecture. Une date de "
        "relecture en orange : la page a changé depuis. La date de l'IA en rouge, sans badge de relecture : "
        "la page n'est pas encore relue.",
    ),
}


def explanation(language):
    """The box of the home page on the AI's part and the badges."""
    title, who, badges = EXPLANATION[language]
    return f'<aside class="provenance-box"><p class="provenance-title">{title}</p><p>{who}</p><p>{badges}</p></aside>'


# The avatars of the two badges, under site/assets.
AVATARS = {"edited": "assets/avatars/ai-robot.svg", "review": "assets/avatars/marc-gardent.webp"}


def page_name(key, language):
    """How site/reviews.toml names a page: its key, then its language."""
    return f"{key}/{language}"


def reviews(path=REVIEWS):
    """Page name -> date of its last review."""
    if not path.exists():
        return {}
    return dict(tomllib.loads(path.read_text(encoding="utf-8")).get("reviewed", {}))


def edits(root=ROOT):
    """Repository path -> date of the last commit that changed it, from one
    walk of the history. Empty, with a reason, where git or its history is
    not there: a shallow clone would date every file to its one commit."""
    try:
        shallow = subprocess.run(
            ["git", "rev-parse", "--is-shallow-repository"], cwd=root, capture_output=True, text=True, check=True
        ).stdout.strip()
        if shallow == "true":
            return {}, "the clone is shallow: fetch the whole history to date the AI edits"
        log = subprocess.run(
            ["git", "log", "--format=%x00%cs", "--name-only"], cwd=root, capture_output=True, text=True, check=True
        ).stdout
    except (OSError, subprocess.CalledProcessError):
        return {}, "git is not there: the AI edits are not dated"
    dates = {}
    for commit in log.split("\0")[1:]:
        lines = commit.strip("\n").split("\n")
        day = datetime.date.fromisoformat(lines[0])
        for path in lines[1:]:
            if path:
                dates.setdefault(path, day)
    return dates, None


def written(day, language):
    """A date as the page's language writes it: 17 December 2026, 17 décembre 2026."""
    return f"{day.day} {MONTHS[language][day.month - 1]} {day.year}"


def state(edited, reviewed):
    """reviewed, stale (edited after the last review) or never (no review)."""
    if reviewed is None:
        return "never"
    if edited is not None and edited > reviewed:
        return "stale"
    return "reviewed"


def badge(kind, avatar, label, value, tone):
    """One badge, as at the top of a README: the avatar and who, then when."""
    return (
        f'<span class="stamp stamp-{kind} stamp-{tone}"><span class="stamp-who">'
        f'<img src="{avatar}" alt="" width="24" height="24"><span>{html.escape(label)}</span></span>'
        f'<span class="stamp-when"><span>{value}</span></span></span>'
    )


def mention(edited, reviewed, language, root=""):
    """The badges under a page's title: when an AI last edited it, in red
    while Marc Gardent has never reviewed the page, and his last review, its
    date in the hot colour when the page changed after it. `root` leads from
    the page to the site's top."""
    words = WORDS[language]

    def stamp(day):
        return f'<time datetime="{day.isoformat()}">{written(day, language)}</time>'

    status = state(edited, reviewed)
    parts = []
    if edited is not None:
        parts.append(badge("edited", root + AVATARS["edited"], words["edited"], stamp(edited), "unread" if status == "never" else "ok"))
    if reviewed is not None:
        parts.append(badge("review", root + AVATARS["review"], words["reviewed"], stamp(reviewed), "wait" if status == "stale" else "ok"))
    return f'<p class="provenance provenance-{status}">{" ".join(parts)}</p>'


def mark(names, day, path=REVIEWS):
    """Record a review of these pages on `day`, keeping the file sorted and its
    comments at the top."""
    text = path.read_text(encoding="utf-8") if path.exists() else "[reviewed]\n"
    head, _, body = text.partition("[reviewed]\n")
    dates = {k: v for k, v in reviews(path).items()}
    for name in names:
        if not re.fullmatch(r"[\w./-]+/(en|fr)", name):
            raise SystemExit(f"{name}: a page is named <key>/<en|fr>, as grease/fr")
        dates[name] = day
    lines = "".join(f'"{name}" = {dates[name].isoformat()}\n' for name in sorted(dates))
    path.write_text(f"{head}[reviewed]\n{lines}", encoding="utf-8")


def main():
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("--all", action="store_true", help="every page, not only those to review")
    parser.add_argument("--mark", nargs="+", metavar="PAGE", help="record Marc Gardent's review of these pages (key/language)")
    parser.add_argument("--date", type=datetime.date.fromisoformat, default=datetime.date.today(), help="the day of that review (default: today)")
    arguments = parser.parse_args()
    if arguments.mark:
        mark(arguments.mark, arguments.date)
        print(f"reviewed on {arguments.date.isoformat()}: {', '.join(arguments.mark)}")
        return

    import build  # noqa: E402: the site knows which sources make each page

    with tempfile.TemporaryDirectory() as out:
        site = build.Site(out).build()
    if site.dating_problem:
        print(f"warning: {site.dating_problem}")
    unknown = sorted(set(reviews()) - {page_name(key, language) for key, language, _ in site.pages})
    for name in unknown:
        print(f"warning: site/reviews.toml names {name}, which is no page of the site")
    rows = []
    for key, language, _ in sorted(site.pages):
        edited, reviewed, sources = site.provenance[(key, language)]
        status = state(edited, reviewed)
        if arguments.all or status != "reviewed":
            rows.append((page_name(key, language), status, edited, reviewed, ", ".join(sources)))
    if not rows:
        print("every page is reviewed since its last AI edit")
        return
    width = max(len(row[0]) for row in rows)
    for name, status, edited, reviewed, sources in rows:
        print(f"{name:<{width}}  {status:<8}  edited {edited or '-'}  reviewed {reviewed or '-'}  {sources}")
    print(f"{sum(row[1] != 'reviewed' for row in rows)} of {len(site.pages)} pages to review")


if __name__ == "__main__":
    main()
