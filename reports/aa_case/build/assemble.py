"""Inject data/data.json into page_template.html -> aa_case.html."""
import os
H = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
t = open(os.path.join(H, 'page_template.html'), encoding='utf-8').read()
d = open(os.path.join(H, 'data', 'data.json'), encoding='utf-8').read()
assert t.count('/*DATA*/null') == 1
open(os.path.join(H, 'aa_case.html'), 'w', encoding='utf-8').write(t.replace('/*DATA*/null', d))
print('wrote aa_case.html')
