"""Optional benchmark adapter for a running local OpenAI-compatible model."""
import json
import sys
import urllib.request


def complete(model, prompt):
    data = {'model': model, 'temperature': 0, 'max_tokens': 512,
            'messages': [{'role': 'user', 'content': prompt}]}
    request = urllib.request.Request('http://127.0.0.1:8000/v1/chat/completions',
                                     data=json.dumps(data).encode(),
                                     headers={'Content-Type': 'application/json'})
    with urllib.request.urlopen(request, timeout=150) as response:
        result = json.load(response)
    text = result['choices'][0]['message']['content'] or ''
    return text, result.get('usage', {}).get('total_tokens')


def unfence(text):
    value = text.strip()
    if value.startswith('```') and value.endswith('```') and '\n' in value:
        return value.split('\n', 1)[1][:-3].strip()
    if value.startswith('`') and value.endswith('`') and value.count('`') == 2:
        return value[1:-1].strip()
    return value


def main(model):
    text, tokens = complete(model, sys.stdin.buffer.read().decode('utf-8'))
    value = unfence(text)
    try:
        answer = json.loads(value)
    except ValueError:
        answer = None
    if not isinstance(answer, list) or not all(isinstance(item, str) for item in answer):
        answer = [text]
    print(json.dumps({'answer': answer, 'tokens': tokens}))


if __name__ == '__main__':
    main(sys.argv[1])
