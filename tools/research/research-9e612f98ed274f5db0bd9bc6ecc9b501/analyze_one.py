from common import *
import argparse,ast
import book_checks,book_diagnostics,reserve_semantics,mechanism_diagnostics,review_prepare,company_action_note
def main(item):
 for p in Path(__file__).parent.glob('*.py'):ast.parse(p.read_text(encoding='utf-8-sig'),filename=str(p))
 for m in [book_checks,book_diagnostics,reserve_semantics,mechanism_diagnostics,company_action_note]:m.main(item)
 review_prepare.prepare(item)
if __name__=='__main__':
 p=argparse.ArgumentParser();p.add_argument('item');main(p.parse_args().item)
