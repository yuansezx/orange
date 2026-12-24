def check_unique[IdType](
    id_to_check: IdType | None,
    exclude_id: IdType | None = None,
) -> bool:
    if id_to_check is None:
        return True
    return exclude_id is not None and id_to_check == exclude_id
