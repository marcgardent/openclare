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
the badge of the AI, in red. The badges lead to the page that explains them
(site/content/ai.md).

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


def badge(kind, who, value, tone, about):
    """One badge, as at the top of a README: who, each with an avatar, then
    when; it leads to `about`, the page that explains the badges. `who` is a
    list of (avatar, label)."""
    people = '<span class="stamp-chevron" aria-hidden="true">›</span>'.join(
        f'<img src="{avatar}" alt="" width="24" height="24"><span>{html.escape(label)}</span>' for avatar, label in who
    )
    return (
        f'<a class="stamp stamp-{kind} stamp-{tone}" href="{about}"><span class="stamp-who">{people}</span>'
        f'<span class="stamp-when"><span>{value}</span></span></a>'
    )


def mention(edited, reviewed, language, root="", about="ai.html"):
    """The badge under a page's title. Never reviewed: "Edited by AI" and the
    day of the AI's last change, in red. Reviewed: "Edited by AI › Reviewed &
    corrected by Marc Gardent" and the day of his last review; when the page
    changed after it, the other way round, "Reviewed & corrected by Marc
    Gardent › Edited by AI", the date in the hot colour. `root` leads from the page to the
    site's top, `about` to the page that explains the badge."""
    words = WORDS[language]

    def stamp(day):
        return f'<time datetime="{day.isoformat()}">{written(day, language)}</time>'

    status = state(edited, reviewed)
    ai = (root + AVATARS["edited"], words["edited"])
    if reviewed is not None:
        marc = (root + AVATARS["review"], words["reviewed"])
        # In the order of the events: an AI edit after the review comes last.
        if status == "stale":
            part = badge("review", [marc, ai], stamp(reviewed), "wait", about)
        else:
            part = badge("review", [ai, marc], stamp(reviewed), "ok", about)
    elif edited is not None:
        part = badge("edited", [ai], stamp(edited), "unread", about)
    else:
        part = ""
    return f'<p class="provenance provenance-{status}">{part}</p>'


EXAMPLES = {
    "en": (
        "Reviewed: the review is later than the last change.",
        "Changed since: the AI edited the page after the review, whose date is in orange.",
        "Not reviewed yet: the date of the AI's last change, in red.",
    ),
    "fr": (
        "Relue : la relecture est postérieure à la dernière modification.",
        "Modifiée depuis : l'IA a édité la page après la relecture, dont la date passe en orange.",
        "Pas encore relue : la date de la dernière modification par l'IA, en rouge.",
    ),
}


def examples(language, root, about):
    """The three states of the badges, each with what it means, for the page
    that explains them."""
    edited, before, after = datetime.date(2026, 12, 16), datetime.date(2026, 12, 10), datetime.date(2026, 12, 17)
    rows = []
    for (e, r), caption in zip(((edited, after), (edited, before), (edited, None)), EXAMPLES[language]):
        rows.append(f'<div class="badge-example">{mention(e, r, language, root, about)}<p>{caption}</p></div>')
    return '<div class="badge-examples">' + "".join(rows) + "</div>"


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
