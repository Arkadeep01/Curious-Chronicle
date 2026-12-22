import json, time
from pathlib import Path
from .metrics import non_empty, word_count, unique_ratio, max_len, has_unsupported_claims

class AIEvaluator:
    def __init__(self, base_dir=None):
        self.base_dir = Path(base_dir or Path(__file__).resolve().parent / 'datasets')

    def load(self, name):
        return json.loads((self.base_dir / name).read_text(encoding='utf-8'))

    def evaluate_title_case(self, case, result):
        titles = [s.get('title','') for s in result.get('suggestions',[])]
        checks = {
            'non_empty': all(non_empty(t) for t in titles) and len(titles) > 0,
            'count_ok': len(titles) >= min(case['expected'].get('min_suggestions',1), case.get('number_of_suggestions',5)) and len(titles) <= case.get('number_of_suggestions',8),
            'max_length_ok': max_len(titles) <= case['expected'].get('max_length',120),
            'unique_ok': unique_ratio(titles) >= 0.99,
            'no_unsupported_claims': not any(has_unsupported_claims(t) for t in titles),
        }
        return {'passed': all(checks.values()), 'checks': checks, 'titles': titles}

    def evaluate_writing_case(self, case, result):
        out = result.get('output','')
        checks = {
            'non_empty': non_empty(out),
            'reasonable_length': word_count(out) >= 3,
            'no_unsupported_claims': not has_unsupported_claims(out),
        }
        return {'passed': all(checks.values()), 'checks': checks, 'word_count': word_count(out)}

    def evaluate_image_case(self, case, result):
        images = result.get('images',[])
        checks = {
            'has_images': len(images) > 0,
            'mime_ok': all(img.get('mime_type') in case['expected']['mime_types'] for img in images),
            'dimensions_ok': all((img.get('width') or 0) > 0 and (img.get('height') or 0) > 0 for img in images),
        }
        return {'passed': all(checks.values()), 'checks': checks, 'count': len(images)}
