import sys

from tapify import test

from disc_cleaner.core.variables import default_variables, run_node_version


@test('variables: run_node_version: output of the command')
def _(t):
    command = [sys.executable, '-c', 'print("v1.2.3")']
    result = run_node_version(command)
    t.equal(result, 'v1.2.3')
    t.end()


@test('variables: run_node_version: missing command is empty')
def _(t):
    t.not_ok(run_node_version(['definitely-not-a-command-xyz']))
    t.end()


@test('variables: default_variables: node_version is a function')
def _(t):
    t.equal(default_variables()['node_version'], run_node_version)
    t.end()
