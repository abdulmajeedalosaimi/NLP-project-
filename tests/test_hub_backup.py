import unittest
from types import SimpleNamespace
from unittest.mock import Mock
from scripts.hub_backup import prepare_repo, backup, run_path

class HubBackupTests(unittest.TestCase):
    def test_private_creation_and_existing_public_repo_rejected(self):
        api=Mock();api.repo_info.return_value=SimpleNamespace(private=False)
        with self.assertRaisesRegex(ValueError,'public'):prepare_repo(api,'owner/repo')
        api.create_repo.assert_called_once_with(repo_id='owner/repo',repo_type='model',private=True,exist_ok=True)
        api.upload_folder.assert_not_called()

    def test_privacy_rechecked_before_upload(self):
        api=Mock();api.repo_info.return_value=SimpleNamespace(private=False)
        with self.assertRaisesRegex(ValueError,'public'):backup(api,'owner/repo','outputs/test','runs/test/adapter')
        api.upload_folder.assert_not_called()

    def test_backup_preserves_remote_and_upload_failure_propagates(self):
        api=Mock();api.repo_info.return_value=SimpleNamespace(private=True)
        api.upload_folder.side_effect=RuntimeError('upload failed')
        with self.assertRaisesRegex(RuntimeError,'upload failed'):backup(api,'owner/repo','outputs/test','runs/test/adapter')
        options=api.upload_folder.call_args.kwargs
        self.assertNotIn('delete_patterns',options)
        self.assertNotIn('run_as_future',options)
        self.assertIn('*.pt',options['allow_patterns'])
        self.assertIn('*.jinja',options['allow_patterns'])

    def test_invalid_remote_path_rejected(self):
        api=Mock()
        for value in ('../escape','a/b',''):
            with self.assertRaises(ValueError):run_path(value)
        with self.assertRaises(ValueError):backup(api,'owner/repo','outputs/test','adapter')
        api.upload_folder.assert_not_called()

if __name__=='__main__':unittest.main()
