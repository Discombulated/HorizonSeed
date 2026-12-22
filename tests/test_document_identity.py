import hashlib
from tools.verify_document_identity import verify


def test_source_bytes_cannot_cross_splits_under_different_names(tmp_path):
    data = b'example source bytes'
    (tmp_path/'a.pdf').write_bytes(data)
    (tmp_path/'b.pdf').write_bytes(data)
    digest = hashlib.sha256(data).hexdigest()
    result = verify({'cases': [
        {'source_file':'a.pdf','source_sha256':digest,'page':1,'split':'development'},
        {'source_file':'b.pdf','source_sha256':digest,'page':2,'split':'holdout'}]}, tmp_path)
    assert not result['pass']
    assert result['errors'][0]['reason'] == 'cross_split_document'


def test_unknown_and_changed_sources_fail(tmp_path):
    (tmp_path/'a.pdf').write_bytes(b'changed')
    result=verify({'cases':[{}, {'source_file':'a.pdf','source_sha256':'a'*64,
                                'page':1,'split':'holdout'}]}, tmp_path)
    assert not result['pass']
    assert [x['reason'] for x in result['errors']] == [
        'missing_or_invalid_source_identity','source_hash_mismatch']
