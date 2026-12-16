"""The user guide under docs/guide/ (#457): its links resolve, each page shows the demo and points at the reference.

The guide is a set of short task pages; docs/web.md stays the reference. These checks read the Markdown only."""
import json
from pathlib import Path
import re

import pytest

ROOT = Path(__file__).resolve().parents[1]
GUIDE = ROOT / 'docs' / 'guide'
IMAGE_MANIFEST = ROOT / '.reader' / 'review' / 'omitted-doc-images.json'
OMITTED_IMAGES = set(json.loads(IMAGE_MANIFEST.read_text())) if IMAGE_MANIFEST.is_file() else set()
TOPICS = ['first-steps', 'keyboard', 'reading-and-layouts', 'margins-and-discussion', 'what-changed-and-versions',
          'search', 'queue-and-history', 'voices-and-chat', 'quizzes-and-writing', 'inbox', 'themes', 'phone']
LINK = re.compile(r'(!?)\[[^\[\]\n]*\]\(([^)\s]+)\)')
SOURCE_FILE = re.compile(r'\bsrc/|\bweb/src/|[\w/-]+\.(?:py|ts|tsx|js|mjs|cjs|css|html)\b')


def pages():
    return sorted(GUIDE.glob('*.md'))


def task_pages():
    return [page for page in pages() if page.name != 'index.md']


def prose(path):
    """The page without fenced code, so a command in a listing is not read as a link or a file name."""
    return re.sub(r'^```.*?^```', '', path.read_text(encoding='utf-8'), flags=re.S | re.M)


def anchors(path):
    """GitHub's heading anchors for a Markdown file."""
    found, seen = set(), {}
    for line in prose(path).splitlines():
        heading = re.match(r'#{1,6}\s+(.*?)\s*#*$', line)
        if not heading:
            continue
        text = re.sub(r'\[([^\]]*)\]\([^)]*\)', r'\1', heading.group(1)).replace('`', '').replace('*', '')
        slug = re.sub(r'[^\w\- ]', '', text.lower()).replace(' ', '-')
        count = seen.get(slug, 0)
        seen[slug] = count + 1
        found.add(slug if not count else f'{slug}-{count}')
    return found


def links(path):
    """(is_image, target) for every relative link on the page."""
    return [(bool(mark), target) for mark, target in LINK.findall(prose(path)) if not re.match(r'[a-z]+:', target)]


def test_the_guide_has_a_page_for_each_task_group():
    assert [page.stem for page in task_pages()] == sorted(TOPICS)
    listed = {target for _, target in links(GUIDE / 'index.md')}
    assert {f'{topic}.md' for topic in TOPICS} <= listed


@pytest.mark.parametrize('name', ['index', *TOPICS])
def test_every_link_on_a_guide_page_resolves(name):
    page = GUIDE / f'{name}.md'
    checked = 0
    for is_image, target in links(page):
        file, _, anchor = target.partition('#')
        destination = (page.parent / file).resolve() if file else page
        archived_image = is_image and destination.is_relative_to(ROOT) and destination.relative_to(ROOT).as_posix() in OMITTED_IMAGES
        assert destination.is_file() or archived_image, f'{page.name}: {target} does not exist'
        if anchor:
            assert anchor in anchors(destination), f'{page.name}: {target} has no such heading'
        checked += 1
    assert checked or name == 'index', f'{page.name} has no links to check'


@pytest.mark.parametrize('name', TOPICS)
def test_each_task_page_shows_the_demo_and_links_its_reference_section(name):
    page = GUIDE / f'{name}.md'
    found = links(page)
    assert any(is_image and target.startswith('../images/guide/') for is_image, target in found), 'no screenshot'
    assert any(not is_image and re.match(r'\.\./[\w-]+\.md#', target) for is_image, target in found), 'no reference section'


@pytest.mark.parametrize('name', ['index', *TOPICS])
def test_no_guide_page_names_a_source_file(name):
    text = LINK.sub('', prose(GUIDE / f'{name}.md'))
    assert SOURCE_FILE.findall(text) == []


@pytest.mark.parametrize('entry', ['docs/index.md', 'README.md'])
def test_navigation_links_the_guide_before_the_reference(entry):
    path = ROOT / entry
    targets = [(path.parent / target.partition('#')[0]).resolve() for _, target in links(path)]
    guide, reference = (GUIDE / 'index.md').resolve(), (ROOT / 'docs' / 'web.md').resolve()
    assert guide in targets, f'{entry} does not link the guide'
    assert targets.index(guide) < targets.index(reference)
