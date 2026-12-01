"""The compiler's problems in the code view: each error and warning of the document's own code is
underlined from the start to the end of the compiler's span (a warning in the color of a note),
and a click selects that span.

Start the editor first (php -S 127.0.0.1:8105 -t src src/php/router.php), then:
    python3 tests/problems_test.py

  - an unclosed delimiter is underlined at the delimiter, an unknown variable under its whole name;
  - an empty span (an expression missing at the end of a line) underlines the token at its place;
  - the list shows "Line L, column C" and the hints; a click selects the span in the code.
Needs Playwright for Python and Google Chrome.
"""
import os
import sys

from playwright.sync_api import sync_playwright

EDITOR_URL = os.environ.get('EDITOR_URL', 'http://127.0.0.1:8105/')
# (name, code, [(class, place, underlined text)]) - the first problems of the list, in order.
CASES = [
    ('unclosed delimiter', '#set page(width: 10cm\n\nHello *world*\n', [('err', 'Line 1, column 10', '(')]),
    ('unknown variable', '#text(fill: reed)[Hello]\n', [('err', 'Line 1, column 13', 'reed')]),
    ('missing expression', '= Title\n\n#let x = \n', [('err', 'Line 3, column 9', ' ')]),
]
results = []


def check_that(name, cond, info=''):
    """Record and print the result of one check.

    Args:
        name (str): what is checked.
        cond (object): the outcome; truthy passes.
        info (object): shown next to a failed check.

    Returns:
        None: the result goes into results.
    """
    results.append((name, bool(cond), info))
    print(('PASS ' if cond else 'FAIL ') + name + (('  -- ' + str(info)) if (info and not cond) else ''))


def set_code(page, code):
    """Puts code into the editor and waits for the compiler.

    Args:
        page (Page): the editor page.
        code (str): the Typst code.

    Returns:
        None: the editor shows the compiled code.
    """
    page.evaluate('code => typstEditor.setCode(code)', code)
    page.evaluate('typstEditor.compiled()')
    page.wait_for_timeout(300)


def read_problems(page):
    """Reads the list and the wavy lines.

    Args:
        page (Page): the editor page.

    Returns:
        tuple[list, list]: (class, place) of each listed problem and (class, text) of each wavy line.
    """
    listed = page.evaluate("""() => [...document.querySelectorAll('#code-error li')].map(item => [
        item.className, item.querySelector('.line-number').textContent.trim()])""")
    lines = page.evaluate("""() => [...document.querySelectorAll('#marks .underline')].map(line => [
        line.classList.contains('err') ? 'err' : 'warn', line.textContent])""")
    return [tuple(item) for item in listed], [tuple(item) for item in lines]


def main():
    """Runs every check and prints the summary.

    Returns:
        None: exits with status 1 on a failure.
    """
    with sync_playwright() as playwright:
        browser = playwright.chromium.launch(executable_path='/usr/bin/google-chrome', headless=True)
        page = browser.new_page(viewport={'width': 1440, 'height': 900})
        errors = []
        page.on('pageerror', lambda error: errors.append(str(error)))
        page.goto(EDITOR_URL + '?lang=en', wait_until='load')
        page.wait_for_function('() => window.typstEditor')
        page.evaluate('typstEditor.compiled()')
        for name, code, expected in CASES:
            set_code(page, code)
            listed, lines = read_problems(page)
            check_that(f'{name}: the list', listed[:len(expected)] == [(kind, place) for kind, place, _ in expected], listed)
            check_that(f'{name}: the wavy line under the span', lines[:len(expected)] == [(kind, text) for kind, _, text in expected], lines)
            page.locator('#code-error [data-prob]').first.click()
            selected = page.evaluate("(() => { const field = document.querySelector('#code'); return field.value.slice(field.selectionStart, field.selectionEnd); })()")
            check_that(f'{name}: a click selects the span', selected == expected[0][2].strip() or (not expected[0][2].strip() and selected in ('', ' ')), repr(selected))
        check_that('no script errors', not errors, errors)
        browser.close()
    failed = [name for name, passed, _ in results if not passed]
    print(f'\n{len(results) - len(failed)} passed, {len(failed)} failed')
    sys.exit(1 if failed else 0)


if __name__ == '__main__':
    main()
