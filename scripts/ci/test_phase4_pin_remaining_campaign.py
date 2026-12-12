"""Prevent incremental coverage campaigns from reusing stale raw evidence."""
from pathlib import Path
import pytest
from phase4_pin_remaining_campaign import fresh_output


def test_old_campaign_is_preserved_and_new_output_has_no_stale_files(tmp_path):
    folder=tmp_path/'campaign';folder.mkdir()
    (folder/'inputs.json').write_text('{"old":true}')
    (folder/'simulation.log').write_text('historical log')
    (folder/'results.xml').write_text('historical result')
    fresh_output(folder)
    assert list(folder.iterdir())==[]
    archived=list(tmp_path.glob('campaign-previous-*'));assert len(archived)==1
    assert (archived[0]/'simulation.log').read_text()=='historical log'
    assert (archived[0]/'results.xml').read_text()=='historical result'


def test_unexplained_output_is_not_renamed_or_deleted(tmp_path):
    folder=tmp_path/'campaign';folder.mkdir();(folder/'notes.txt').write_text('someone else')
    with pytest.raises(ValueError,match='unexplained campaign output'):fresh_output(folder)
    assert (folder/'notes.txt').read_text()=='someone else'
    assert not list(tmp_path.glob('campaign-previous-*'))


def test_fresh_campaign_starts_empty(tmp_path):
    folder=tmp_path/'campaign';fresh_output(folder)
    assert folder.is_dir() and not list(folder.iterdir())
