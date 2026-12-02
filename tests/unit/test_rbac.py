import pytest

from app.services.rbac import (
    PermissionDenied,
    Role,
    is_same_organization,
    require_permission,
    role_has_permission,
)


def test_administrator_can_manage_members():
    assert role_has_permission(Role.ADMINISTRATOR.value, "org:manage_members")


def test_viewer_cannot_manage_members():
    assert not role_has_permission(Role.VIEWER.value, "org:manage_members")


def test_editor_can_upload_but_not_manage_org_settings():
    assert role_has_permission(Role.EDITOR.value, "asset:upload")
    assert not role_has_permission(Role.EDITOR.value, "org:manage_settings")


def test_viewer_can_view_and_download_only():
    assert role_has_permission(Role.VIEWER.value, "asset:view")
    assert role_has_permission(Role.VIEWER.value, "asset:download")
    assert not role_has_permission(Role.VIEWER.value, "asset:upload")
    assert not role_has_permission(Role.VIEWER.value, "asset:delete")


def test_unknown_permission_raises_keyerror():
    with pytest.raises(KeyError):
        role_has_permission(Role.ADMINISTRATOR.value, "nonexistent:permission")


def test_require_permission_raises_permission_denied():
    with pytest.raises(PermissionDenied):
        require_permission(Role.VIEWER.value, "asset:upload")
    require_permission(Role.EDITOR.value, "asset:upload")  # should not raise


def test_is_same_organization():
    assert is_same_organization("org-1", "org-1") is True
    assert is_same_organization("org-1", "org-2") is False
    assert is_same_organization("", "org-2") is False
    assert is_same_organization(None, "org-2") is False
