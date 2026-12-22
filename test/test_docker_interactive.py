import os
import subprocess
import time

import pytest
from ib_insync import IB, util, Forex

from conftest import stop_container

IMAGE_NAME = os.environ['IMAGE_NAME']

@pytest.fixture(scope='function')
def ib_docker(request):
    account = os.environ['IB_ACCOUNT']
    password = os.environ['IB_PASSWORD']
    trading_mode = os.environ['TRADING_MODE']

    # run a container
    docker_id = subprocess.check_output(
        ['docker', 'run', 
        '--env', 'IB_ACCOUNT={}'.format(account),
        '--env', 'IB_PASSWORD={}'.format(password),
        '--env', 'TRADING_MODE={}'.format(trading_mode),
        '-p', '4002:4002',
        '-d', IMAGE_NAME]).decode().strip()
    
    # at the end of the test suite, destroy the container
    def remove_container():
        stop_container(docker_id, graceful=True)
    request.addfinalizer(remove_container)
    yield docker_id


CONNECT_RETRY_EXCEPTIONS = (
    ConnectionError, ConnectionRefusedError, OSError, TimeoutError,
)


def _connect_with_retry(ib, host, port, client_id, wait_seconds):
    """Poll-connect to the gateway until it accepts or `wait_seconds` elapse."""
    deadline = time.monotonic() + wait_seconds
    while not ib.isConnected() and time.monotonic() < deadline:
        remaining = deadline - time.monotonic()
        if remaining <= 0:
            break
        try:
            IB.sleep(1)
            ib.connect(
                host, port, clientId=client_id, timeout=min(15, max(1, remaining))
            )
        except CONNECT_RETRY_EXCEPTIONS:
            pass
    if not ib.isConnected():
        pytest.fail(
            f"Timed out after {wait_seconds}s connecting to {host}:{port}"
        )


def test_ibgw_interactive(ib_docker):
    ib = IB()
    try:
        _connect_with_retry(ib, 'localhost', 4002, client_id=998, wait_seconds=120)

        contract = Forex('EURUSD')
        bars = ib.reqHistoricalData(
            contract, endDateTime='', durationStr='30 D',
            barSizeSetting='1 hour', whatToShow='MIDPOINT', useRTH=True)

        print(util.df(bars))
    finally:
        ib.disconnect()


def test_ibgw_restart(ib_docker):
    subprocess.check_output(
        ['docker', 'container', 'stop', ib_docker]).decode().strip()
    subprocess.check_output(
        ['docker', 'container', 'start', ib_docker]).decode().strip()

    ib = IB()
    try:
        _connect_with_retry(ib, 'localhost', 4002, client_id=998, wait_seconds=60)

        contract = Forex('EURUSD')
        bars = ib.reqHistoricalData(
            contract, endDateTime='', durationStr='30 D',
            barSizeSetting='1 hour', whatToShow='MIDPOINT', useRTH=True)

        print(util.df(bars))
    finally:
        ib.disconnect()
