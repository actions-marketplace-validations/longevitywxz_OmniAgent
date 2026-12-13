from pathlib import Path
from omniagent.policy import Policy
from omniagent.gate import Gate


def policy():return Policy.from_file(Path(__file__).parent/'policy.json')


def gate():return Gate(policy())


def records(ref='1'):
    return [dict(model='Model A',version='v1',dataset='Test',hardware='CPU',framework='torch',
                 accuracy='91',accuracy_unit='%',latency='72',latency_unit='ms',ref=ref)]
