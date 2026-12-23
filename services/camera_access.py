import ipaddress


def is_private_or_loopback(remote_addr):
    if not remote_addr:
        return True
    try:
        address = ipaddress.ip_address(remote_addr)
    except ValueError:
        return False
    return address.is_loopback or address.is_private
