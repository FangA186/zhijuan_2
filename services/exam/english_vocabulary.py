"""Conservative word-choice scope guard; never substitutes for teaching review."""
import re

_SINGLE_WORD = re.compile(r"[A-Za-z]{2,}(?:[-'][A-Za-z]+)*")
_GRAMMAR_WORDS = frozenset('a an the this that these those I you he she it we they me him her us them '
                         'in on at to of for from with by and or but if as than am be been being '
                         'do does did have has had can could may might must shall should will would not'.casefold().split())
_IRREGULAR_BASES = {'has': 'have', 'had': 'have', 'is': 'be', 'are': 'be', 'was': 'be', 'were': 'be',
                    'went': 'go', 'gone': 'go', 'did': 'do', 'done': 'do'}


def _possible_inflected_base(word, allowed):
    """A registered possible base means REVIEW, not permission or semantic equivalence."""
    roots = {_IRREGULAR_BASES.get(word)}
    for suffix in ('s', 'es', 'ed', 'ing', 'er', 'est'):
        if word.endswith(suffix) and len(word) > len(suffix) + 1:
            root = word[:-len(suffix)]
            roots.update((root, root + 'e'))
            if len(root) > 2 and root[-1] == root[-2]:
                roots.add(root[:-1])
    for suffix in ('ies', 'ied'):
        if word.endswith(suffix) and len(word) > len(suffix) + 1:
            roots.add(word[:-len(suffix)] + 'y')
    return bool(roots & allowed)


def out_of_scope_choice_words(candidate, allowed):
    """Only all-single-word choices expose a determinate examined-word boundary."""
    if not isinstance(candidate, dict):
        return []
    allowed = set(allowed)
    answers = {a.get('local_question_id'): a.get('correct_option_ids', [])
               for a in candidate.get('private', {}).get('answers', []) if isinstance(a, dict)}
    found = set()

    def walk(question):
        if not isinstance(question, dict):
            return
        if question.get('kind') in {'single_choice', 'multiple_choice'}:
            words = {}
            options = question.get('options', [])
            for option in options:
                blocks = option.get('content', [])
                if not blocks or any(b.get('type') != 'text' for b in blocks):
                    break
                text = ''.join(b.get('text', '') for b in blocks).strip()
                if not _SINGLE_WORD.fullmatch(text):
                    break
                words[option.get('id')] = text.casefold()
            else:
                selected = answers.get(question.get('local_id'), [])
                if options and selected and all(key in words for key in selected):
                    for key in selected:
                        word = words[key]
                        if (word not in allowed and word not in _GRAMMAR_WORDS and "'" not in word
                                and not _possible_inflected_base(word, allowed)):
                            found.add(word)
        for child in question.get('children', []):
            walk(child)

    walk(candidate.get('public'))
    return sorted(found)
