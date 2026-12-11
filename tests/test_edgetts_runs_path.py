"""Regression: the EdgeTTS run log belongs to the add-on ROOT, not the package.

The add-on's canonical user-files directory is ``anki_utils.get_user_files_dir()``
= ``os.path.join(addon_dir, '..', 'user_files')``.  ``edgetts_metrics`` defaulted
to ``os.path.join(_ADDON_DIR, 'user_files', ...)``, i.e. it wrote
``addons21/<id>/superfreetts_addon/user_files/edgetts_runs.jsonl`` - a directory
no user, log viewer or cleanup path looks at.

The test only reads the default path; the explicit override
(``set_runs_path``) stays untouched, so the other metrics tests are unaffected.
"""

import os

from superfreetts_addon import edgetts_metrics


def test_default_runs_path_uses_the_addon_root_user_files():
    try:
        edgetts_metrics.set_runs_path(None)
        path = edgetts_metrics.get_runs_path()
    finally:
        edgetts_metrics.set_runs_path(None)

    expected_suffix = os.path.join("user_files", edgetts_metrics.DEFAULT_RUNS_FILENAME)
    assert path.endswith(expected_suffix)

    # addon_root is the directory that CONTAINS the package directory.
    addon_root = os.path.dirname(os.path.dirname(os.path.abspath(edgetts_metrics.__file__)))
    assert path == os.path.join(addon_root, "user_files", edgetts_metrics.DEFAULT_RUNS_FILENAME)

    # The buggy default nested user_files inside the package directory.
    user_files_dir = os.path.dirname(path)
    assert os.path.basename(user_files_dir) == "user_files"
    assert os.path.basename(os.path.dirname(user_files_dir)) != "superfreetts_addon"
    assert not path.startswith(os.path.join(addon_root, "superfreetts_addon") + os.sep)
