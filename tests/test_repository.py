import pytest

from miyar.repository import SQLiteRepository


@pytest.fixture
def repo(tmp_path):
    return SQLiteRepository(tmp_path / "miyar.sqlite3")


def test_user_password_authentication_and_role_boundary(repo):
    user = repo.create_user("person@example.com", "a-very-long-password", "Person")
    assert repo.authenticate("PERSON@example.com", "a-very-long-password")["id"] == user["id"]
    assert repo.authenticate("person@example.com", "incorrect-password") is None
    with pytest.raises(ValueError):
        repo.create_user("another@example.com", "short", "Another")
    with pytest.raises(PermissionError):
        repo.create_plan(user["id"], "Plan", 0, "")


def test_admin_plan_and_receipt_status_transition(repo, tmp_path):
    repo.ensure_first_admin("admin@example.com", "secure-admin-password")
    admin = repo.authenticate("admin@example.com", "secure-admin-password")
    customer = repo.create_user("customer@example.com", "secure-customer-password", "Customer")
    plan_id = repo.create_plan(admin["id"], "Starter", 12.5, "Defined by admin")

    receipt_file = tmp_path / "receipt.pdf"
    receipt_file.write_bytes(b"%PDF-1.4")
    receipt_id, subscription_id = repo.create_payment_request(
        customer["id"], plan_id, str(receipt_file), "../../receipt.pdf"
    )
    payment = repo.list_user_payments(customer["id"])[0]
    assert payment["receipt_status"] == "pending"
    assert payment["subscription_status"] == "pending_review"
    assert repo.receipt_path_for_owner(customer["id"], receipt_id)
    assert repo.receipt_path_for_owner("someone-else", receipt_id) is None
    assert repo.receipt_path_for_owner("someone-else", receipt_id, is_admin=True)

    with pytest.raises(PermissionError):
        repo.verify_receipt(customer["id"], receipt_id, True)
    assert repo.list_user_payments(customer["id"])[0]["subscription_status"] == "pending_review"

    repo.verify_receipt(admin["id"], receipt_id, True, "Transfer verified")
    approved = repo.list_user_payments(customer["id"])[0]
    assert approved["receipt_status"] == "approved"
    assert approved["subscription_status"] == "active"
    assert approved["note"] == "Transfer verified"
    with pytest.raises(ValueError):
        repo.verify_receipt(admin["id"], receipt_id, False)


def test_rejected_receipt_does_not_activate_subscription(repo, tmp_path):
    repo.ensure_first_admin("admin@example.com", "secure-admin-password")
    admin = repo.authenticate("admin@example.com", "secure-admin-password")
    customer = repo.create_user("customer@example.com", "secure-customer-password", "Customer")
    plan_id = repo.create_plan(admin["id"], "Basic", 0, "")
    receipt_id, _ = repo.create_payment_request(customer["id"], plan_id, str(tmp_path / "r.pdf"), "r.pdf")
    repo.verify_receipt(admin["id"], receipt_id, False, "Unclear receipt")
    result = repo.list_user_payments(customer["id"])[0]
    assert result["receipt_status"] == "rejected"
    assert result["subscription_status"] == "rejected"


def test_saved_datasets_are_persistent_and_private_to_their_owner(repo):
    owner = repo.create_user("owner@example.com", "owner-secure-password", "Owner")
    other = repo.create_user("other@example.com", "other-secure-password", "Other")
    content = b"product,sales\nTea,12.5\n"
    mapping = {"product": "product", "amount": "sales"}

    dataset_id = repo.save_dataset(
        owner["id"], "Quarterly sales", "sales.csv", content, mapping, 1,
        ["product", "sales"],
    )

    assert repo.list_datasets(owner["id"])[0]["id"] == dataset_id
    assert repo.list_datasets(other["id"]) == []
    assert repo.get_dataset(other["id"], dataset_id) is None
    assert repo.get_dataset(owner["id"], dataset_id)["content"] == content

    changed_mapping = {"product": "product", "amount": None}
    repo.update_dataset_mapping(owner["id"], dataset_id, changed_mapping)
    assert repo.get_dataset(owner["id"], dataset_id)["mapping"] == changed_mapping
    assert not repo.delete_dataset(other["id"], dataset_id)
    assert repo.delete_dataset(owner["id"], dataset_id)
    assert repo.get_dataset(owner["id"], dataset_id) is None
