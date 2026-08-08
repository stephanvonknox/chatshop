from features.certification.domains import certification as certification_ops


def process_upload(file, *, upload_root, uploaded_by):
    return certification_ops.store_uploaded_certification(file, upload_root=upload_root, uploaded_by=uploaded_by)


def find_latest(*, upload_root):
    return certification_ops.find_latest(upload_root=upload_root)
