import sys
from pathlib import Path
from unittest.mock import patch, MagicMock
sys.path.insert(0, str(Path(__file__).parent.parent / 'src'))

from transcribe import transcribe_call, transcribe_dump


def _make_whisperx_mock():
    """Return a MagicMock that mimics the whisperx module."""
    mock_model = MagicMock()
    mock_model.transcribe.return_value = {
        'segments': [{'start': 0.0, 'end': 1.0, 'text': 'Hello'}],
        'language': 'en',
    }

    mock_wx = MagicMock()
    mock_wx.load_model.return_value = mock_model
    mock_wx.load_audio.return_value = MagicMock()
    mock_wx.load_align_model.return_value = (MagicMock(), {})
    mock_wx.align.return_value = {'segments': [
        {'start': 0.0, 'end': 1.0, 'text': 'Hello', 'words': []}
    ]}
    mock_wx.DiarizationPipeline.return_value = MagicMock(
        return_value=MagicMock()
    )
    mock_wx.assign_word_speakers.return_value = {'segments': [
        {'start': 0.0, 'end': 1.0, 'text': 'Hello', 'speaker': 'SPEAKER_00'}
    ]}
    return mock_wx


def test_transcribe_call_returns_segments_and_language():
    mock_wx = _make_whisperx_mock()
    with patch('transcribe.whisperx', mock_wx):
        result = transcribe_call(Path('/tmp/a.wav'), 'hf_tok')
        assert result['language'] == 'en'
        assert result['segments'][0]['speaker'] == 'SPEAKER_00'


def test_transcribe_call_uses_cpu_int8():
    mock_wx = _make_whisperx_mock()
    with patch('transcribe.whisperx', mock_wx):
        transcribe_call(Path('/tmp/a.wav'), 'hf_tok')
        mock_wx.load_model.assert_called_once_with(
            'large-v3-turbo', 'cpu', compute_type='int8'
        )


def test_transcribe_dump_returns_plain_text():
    mock_wx = _make_whisperx_mock()
    with patch('transcribe.whisperx', mock_wx):
        result = transcribe_dump(Path('/tmp/b.wav'))
        assert result['language'] == 'en'
        assert 'Hello' in result['text']


def test_transcribe_dump_does_not_call_diarization():
    mock_wx = _make_whisperx_mock()
    with patch('transcribe.whisperx', mock_wx):
        transcribe_dump(Path('/tmp/b.wav'))
        mock_wx.DiarizationPipeline.assert_not_called()


def test_transcribe_call_passes_hf_token_to_diarization():
    mock_wx = _make_whisperx_mock()
    with patch('transcribe.whisperx', mock_wx):
        transcribe_call(Path('/tmp/a.wav'), 'hf_tok')
        mock_wx.DiarizationPipeline.assert_called_once_with(
            use_auth_token='hf_tok', device='cpu'
        )
