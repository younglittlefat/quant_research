import json
from types import SimpleNamespace
import pytest
from quant_research.adapters.storage import read_json, write_json, file_hash
import aer_energy_annual_input as source


@pytest.mark.parametrize('payload,accepted',[(b'<html>not a PDF</html>',False),(b'%PDF-1.4\nfixture\n%%EOF',True)])
def test_native_response_is_retained_while_original_collector_controls_admission(tmp_path,monkeypatch,payload,accepted):
    out=tmp_path/'out'; prep=tmp_path/'prep'; out.mkdir(); prep.mkdir()
    monkeypatch.setattr(source,'OUT',out); monkeypatch.setattr(source,'PREP',prep)
    write_json(prep/'requests.json',{'requests':[{'id':'annual2023','url':source.URL,'expected':'pdf'}],'max_bytes':8388608})
    write_json(prep/'transport-spec.json',{'arguments':source.native_arguments()})
    write_json(prep/'curl-runtime.json',{'engineering_fixture':True})
    calls=[]
    def run(args,**kwargs):
        calls.append(args)
        (out/'transport/response.body').write_bytes(payload)
        metrics={'http_code':200,'content_type':'application/pdf' if accepted else 'text/html','size_download':len(payload),'num_redirects':0}
        return SimpleNamespace(returncode=0,stdout=json.dumps(metrics).encode(),stderr=b'')
    monkeypatch.setattr(source.subprocess,'run',run)
    source.capture()
    result=read_json(out/'capture.json'); receipt=read_json(out/'transport/receipt.json')
    assert result['calls']==1 and result['requests'][0]['status']==('received' if accepted else 'unavailable')
    assert (out/'documents/annual2023.pdf').exists()==accepted
    assert (out/'transport/response.body').read_bytes()==payload
    assert receipt['body_ref']['sha256']==file_hash(out/'transport/response.body')
    assert receipt['content_type']==('application/pdf' if accepted else 'text/html')
    with pytest.raises(AssertionError): source.capture()
    assert len(calls)==1 and '--disable' in calls[0] and '--insecure' not in calls[0]
