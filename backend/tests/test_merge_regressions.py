"""Regression checks for the merged AI modules; no PostgreSQL or downloads needed."""
from types import SimpleNamespace

import pytest
import torch

from app.ml import classifier, duplicate
from app.ml.categories import CATEGORIES, canonical_category, category_info
from app.ml.priority import volume_priority
from app.services.priority_prediction import predict_incident_priority


def test_restored_categories():
    assert len(CATEGORIES) == 12
    assert set(CATEGORIES) == set(classifier.ID2LABEL.values())
    for name, info in CATEGORIES.items():
        assert canonical_category(' ' + name.upper() + ' ') == name
        assert category_info(name) == info
        assert info['default_priority'] in {'low', 'medium', 'high', 'critical'}
        assert info['duration_minutes'] > 0
    assert canonical_category(None) is None
    assert canonical_category('not a category') is None
    assert category_info(None) == CATEGORIES['Other']
    assert category_info('Electrical')['duration_minutes'] == 90
    assert category_info('Safety & Security')['default_priority'] == 'high'


def test_classifier_reads_logits(monkeypatch):
    class Tokenizer:
        def __call__(self, text, **kwargs):
            assert kwargs['max_length'] == 128
            return {'input_ids': torch.tensor([[1, 2]]), 'attention_mask': torch.tensor([[1, 1]])}

    class Model:
        def __call__(self, **kwargs):
            logits = torch.zeros(1, 12)
            logits[0, 1] = 8
            logits[0, 2] = 4
            logits[0, 5] = 3
            return SimpleNamespace(logits=logits)

    monkeypatch.setattr(classifier, '_load', lambda: (torch, Tokenizer(), Model(), torch.device('cpu')))
    result = classifier.classify('Switchboard not working')
    assert result['category'] == 'Electrical'
    assert 0.9 < result['confidence'] <= 1
    assert [r['category'] for r in result['alternatives']] == ['Plumbing & Water Supply', 'IT & Networking']
    assert classifier.predict_complaint('Switchboard') == (result['category'], result['confidence'])


def test_priority_defaults_and_safety():
    assert predict_incident_priority('Issue', 'Needs attention', 'Safety & Security')['predicted_priority'] == 'high'
    assert predict_incident_priority('Fire', 'Flames spreading', 'Other')['predicted_priority'] == 'critical'
    assert volume_priority('a', {'a': 10, 'b': 2, 'c': 1}) == 'high'


@pytest.mark.parametrize('address,distance,expected', [('', .001, 'REVIEW'), ('', .00001, 'DUPLICATE'), ('AB1', .001, 'DUPLICATE')])
def test_duplicate_needs_real_location_evidence(monkeypatch, address, distance, expected):
    monkeypatch.setattr(duplicate, 'generate_embedding', lambda text: text)
    monkeypatch.setattr(duplicate, 'calculate_similarity', lambda a,b: .9 if a == b else .1)
    new = {'complaint_text': 'water leak', 'address': address, 'category': 'Plumbing & Water Supply', 'latitude': 27.6, 'longitude': 77.6}
    old = {**new, 'incident_id': 'existing', 'latitude': 27.6 + distance}
    assert duplicate.decide(new, [old])['status'] == expected
