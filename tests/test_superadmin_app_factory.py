import io
import json
import zipfile

import pytest

from superadmin.app import app as superadmin_app
from superadmin.app_factory import (
    FeatureCatalogError,
    create_bundle_zip,
    create_app_bundle,
    load_catalog,
    resolve_features,
    slugify,
)


def test_catalog_loads_and_contains_required_layer_a_features():
    catalog = load_catalog()
    feature_ids = {feature["id"] for feature in catalog["features"]}

    assert catalog["layer"] == "A"
    assert "core_storefront" in feature_ids
    assert "product_catalog" in feature_ids
    assert "cart" in feature_ids
    assert "checkout" in feature_ids
    assert "phonepe_payments" in feature_ids


def test_resolve_features_auto_enables_dependencies_and_defaults():
    catalog = load_catalog()
    resolved = resolve_features(catalog, ["phonepe_payments"])

    assert "phonepe_payments" in resolved["enabled"]
    assert "checkout" in resolved["enabled"]
    assert "cart" in resolved["enabled"]
    assert "product_catalog" in resolved["enabled"]
    assert "core_storefront" in resolved["enabled"]


def test_resolve_features_rejects_unknown_feature():
    catalog = load_catalog()

    with pytest.raises(FeatureCatalogError):
        resolve_features(catalog, ["made_up_feature"])


def test_resolve_subfeature_auto_enables_parent_and_default_children():
    catalog = load_catalog()
    resolved = resolve_features(catalog, ["cart.drawer"])

    assert "cart" in resolved["enabled"]
    assert "product_catalog" in resolved["enabled"]
    assert "cart.drawer" in resolved["enabled_subfeatures"]
    assert "cart.add_item" in resolved["enabled_subfeatures"]


def test_slugify_produces_stable_docker_safe_slug():
    assert slugify("Client Honey Store!") == "client-honey-store"


def test_create_app_bundle_writes_isolated_artifacts(tmp_path):
    result = create_app_bundle(
        app_name="Client Honey Store",
        selected_features=["cart", "checkout", "cod_payments"],
        output_root=tmp_path,
        host_port=19090,
    )

    app_dir = tmp_path / "client-honey-store"
    compose = (app_dir / "docker-compose.yml").read_text(encoding="utf-8")
    config = json.loads((app_dir / "app.config.json").read_text(encoding="utf-8"))

    assert result["slug"] == "client-honey-store"
    assert (app_dir / ".env").exists()
    assert (app_dir / "backend" / "app.py").exists()
    assert (app_dir / "backend" / "Dockerfile").exists()
    assert (app_dir / "backend" / "docker-entrypoint.sh").exists()
    assert (app_dir / "backend" / "init_generated_app.py").exists()
    assert (app_dir / "frontend" / "landingPage.html").exists()
    assert (app_dir / "frontend" / "static").is_dir()
    assert (app_dir / "nginx.Dockerfile").exists()
    assert (app_dir / "nginx.conf").exists()
    assert (app_dir / "smoke-test.py").exists()
    assert "context: ./backend" in compose
    assert "dockerfile: nginx.Dockerfile" in compose
    assert "/usr/share/nginx/html:ro" not in compose
    assert "19090:80" in compose
    assert "ENTRYPOINT" in (app_dir / "backend" / "Dockerfile").read_text(encoding="utf-8")
    assert "init_sample_data" in (app_dir / "backend" / "init_generated_app.py").read_text(encoding="utf-8")
    assert config["features"]["cod_payments"] is True
    assert config["features"]["phonepe_payments"] is False
    assert config["subfeatures"]["cart.drawer"] is True
    assert config["subfeatures"]["phonepe_payments.initiate"] is False
    assert "runtime enforcement is the next gated milestone" in "\n".join(config["notes"]).lower()


def test_create_bundle_zip_includes_only_generated_bundle_files(tmp_path):
    create_app_bundle(
        app_name="Client Honey Store",
        selected_features=["cart", "checkout", "cod_payments"],
        output_root=tmp_path,
        host_port=19090,
    )

    filename, zip_bytes = create_bundle_zip("client-honey-store", output_root=tmp_path)

    assert filename == "client-honey-store-docker-bundle.zip"
    with zipfile.ZipFile(io.BytesIO(zip_bytes)) as archive:
        names = set(archive.namelist())

    assert {
        "client-honey-store/.env",
        "client-honey-store/FEATURES.md",
        "client-honey-store/README.md",
        "client-honey-store/app.config.json",
        "client-honey-store/docker-compose.yml",
        "client-honey-store/nginx.Dockerfile",
        "client-honey-store/nginx.conf",
        "client-honey-store/smoke-test.py",
        "client-honey-store/backend/app.py",
        "client-honey-store/backend/Dockerfile",
        "client-honey-store/backend/docker-entrypoint.sh",
        "client-honey-store/backend/init_generated_app.py",
        "client-honey-store/backend/requirements.txt",
        "client-honey-store/frontend/landingPage.html",
        "client-honey-store/frontend/static/js/alpine-api.js",
    }.issubset(names)
    assert "client-honey-store/backend/.env" not in names
    assert not any("/node_modules/" in name for name in names)
    assert not any(name.endswith(".db") for name in names)


def test_create_bundle_zip_rejects_bad_or_missing_slugs(tmp_path):
    with pytest.raises(FeatureCatalogError):
        create_bundle_zip("../escape", output_root=tmp_path)

    with pytest.raises(FeatureCatalogError):
        create_bundle_zip("not-existing", output_root=tmp_path)


def test_create_bundle_zip_upgrades_legacy_generated_folder(tmp_path):
    legacy_dir = tmp_path / "legacy-store"
    legacy_dir.mkdir()
    (legacy_dir / ".env").write_text("APP_NAME=Legacy Store\n", encoding="utf-8")
    (legacy_dir / "app.config.json").write_text(
        json.dumps({"app_name": "Legacy Store", "enabled_features": ["cart"]}),
        encoding="utf-8",
    )
    (legacy_dir / "docker-compose.yml").write_text(
        'services:\n  nginx:\n    ports:\n      - "19999:80"\n',
        encoding="utf-8",
    )
    (legacy_dir / "nginx.conf").write_text("server { listen 80; }\n", encoding="utf-8")
    (legacy_dir / "FEATURES.md").write_text("Legacy\n", encoding="utf-8")
    (legacy_dir / "README.md").write_text("Legacy\n", encoding="utf-8")

    filename, zip_bytes = create_bundle_zip("legacy-store", output_root=tmp_path)

    assert filename == "legacy-store-docker-bundle.zip"
    with zipfile.ZipFile(io.BytesIO(zip_bytes)) as archive:
        names = set(archive.namelist())
        compose = archive.read("legacy-store/docker-compose.yml").decode("utf-8")
        config = json.loads(archive.read("legacy-store/app.config.json").decode("utf-8"))

    assert "legacy-store/backend/app.py" in names
    assert "legacy-store/frontend/landingPage.html" in names
    assert "legacy-store/nginx.Dockerfile" in names
    assert "legacy-store/smoke-test.py" in names
    assert "legacy-store/backend/docker-entrypoint.sh" in names
    assert "legacy-store/backend/init_generated_app.py" in names
    assert "context: ./backend" in compose
    assert "dockerfile: nginx.Dockerfile" in compose
    assert "19999:80" in compose
    assert config["subfeatures"]["cart.drawer"] is True
    assert config["enabled_subfeatures"]


def test_download_route_returns_zip_bundle(tmp_path):
    create_app_bundle(
        app_name="Download Store",
        selected_features=["cart", "checkout"],
        output_root=tmp_path,
        host_port=19091,
    )

    superadmin_app.config["TESTING"] = True
    superadmin_app.config["APP_FACTORY_OUTPUT_ROOT"] = tmp_path
    client = superadmin_app.test_client()
    response = client.get("/apps/download-store/download")

    assert response.status_code == 200
    assert response.mimetype == "application/zip"
    assert "download-store-docker-bundle.zip" in response.headers["Content-Disposition"]
    with zipfile.ZipFile(io.BytesIO(response.data)) as archive:
        assert "download-store/docker-compose.yml" in archive.namelist()
        assert "download-store/app.config.json" in archive.namelist()
        assert "download-store/backend/app.py" in archive.namelist()
        assert "download-store/backend/init_generated_app.py" in archive.namelist()
        assert "download-store/frontend/landingPage.html" in archive.namelist()


def test_superadmin_page_renders_nested_subfeature_checkboxes():
    superadmin_app.config["TESTING"] = True
    client = superadmin_app.test_client()
    response = client.get("/")

    assert response.status_code == 200
    html = response.data.decode("utf-8")
    assert 'name="subfeatures"' in html
    assert 'value="cart.drawer"' in html
    assert 'id="subfeature-count"' in html


def test_download_route_404s_for_missing_bundle(tmp_path):
    superadmin_app.config["TESTING"] = True
    superadmin_app.config["APP_FACTORY_OUTPUT_ROOT"] = tmp_path
    client = superadmin_app.test_client()

    assert client.get("/apps/not-existing/download").status_code == 404
