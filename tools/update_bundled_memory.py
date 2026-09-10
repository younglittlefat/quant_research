"""One generated package projection; published decision index is authoritative."""
from publish_research import refresh_memory

if __name__=='__main__':
    memory=refresh_memory()
    print('Bundled',len(memory['decisions']),'published decisions from',len(memory['decision_sources']),'authoritative indexes')
