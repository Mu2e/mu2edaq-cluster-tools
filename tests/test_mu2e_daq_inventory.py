"""!
@file test_mu2e_daq_inventory.py
@brief Checks on the shipped Mu2e DAQ inventory, config/mu2e_daq.yaml.

The other tests use synthetic YAML; these load the real file and pin the
facts operators depend on: the MC-1 gateways are listed, and the MC-1
farm jumps through g2gateway01 as mu2eshift (the gateway authorizes only
mu2eshift and mu2edaq), whatever the destination account. Hermetic: the
file is only parsed and commands are only built, never run.
"""

from pathlib import Path

import pytest

from mu2edaq_cluster_tools.ssh_selector import CURRENT_USER, load_config


## Path of the shipped inventory under test.
INVENTORY = Path(__file__).resolve().parent.parent / "config" / "mu2e_daq.yaml"


@pytest.fixture(scope="module")
def cfg():
    """!
    @brief The parsed config/mu2e_daq.yaml.
    @return Config loaded with load_config().
    """
    return load_config(INVENTORY)


def _hosts(cfg, group):
    """!
    @brief Hosts of one group, in file order.
    @param cfg    Parsed Config.
    @param group  Group name.
    @return List of Host objects whose group is *group*.
    """
    return [h for h in cfg.hosts if h.group == group]


class TestInventoryShape:
    """!
    @brief Totals and group membership of the shipped inventory.
    """

    def test_host_count(self, cfg):
        """!
        @brief 77 hosts: 75 before the two MC-1 gateways were added.
        """
        assert len(cfg.hosts) == 77

    def test_every_host_group_is_listed(self, cfg):
        """!
        @brief Every host's group appears in grouplist (none fall to "Other").
        """
        assert {h.group for h in cfg.hosts} <= set(cfg.grouplist)

    def test_grouplist(self, cfg):
        """!
        @brief Display order, with MC1 Gateways right after Gateways.
        """
        assert cfg.grouplist == [
            "Gateways",
            "MC1 Gateways",
            "DAQ Control",
            "Farm MC2",
            "Farm MC1",
            "MC1 Control Room",
            "Timing Controls",
            "DCS",
            "Tracker",
            "Calorimeter",
            "Cosmic Ray Veto",
            "Stopping Target Monitor",
            "Test Stand",
            "VNC",
        ]


class TestMC1Gateways:
    """!
    @brief The MC-1 enclave ingress hosts g2gateway01 and g2gateway02.
    """

    def test_hosts(self, cfg):
        """!
        @brief Both gateways are in the group.
        """
        assert [h.hostname for h in _hosts(cfg, "MC1 Gateways")] == [
            "g2gateway01.fnal.gov",
            "g2gateway02.fnal.gov",
        ]

    def test_users(self, cfg):
        """!
        @brief Users follow the other groups: default, mu2edaq, mu2eshift.
        """
        for h in _hosts(cfg, "MC1 Gateways"):
            assert h.users == ["default", "mu2edaq", "mu2eshift"]

    def test_direct(self, cfg):
        """!
        @brief Gateways are reached directly, with no jump host.
        """
        for h in _hosts(cfg, "MC1 Gateways"):
            assert h.proxy_jump is None
            assert h.ssh_command("mu2eshift") == ["ssh", "-l", "mu2eshift", h.hostname]


class TestFarmMC1Jump:
    """!
    @brief Farm MC1 jumps through g2gateway01 as mu2eshift.
    """

    def test_all_workers_jump_as_mu2eshift(self, cfg):
        """!
        @brief All 18 workers use g2gateway01 with proxy_user mu2eshift.
        """
        workers = _hosts(cfg, "Farm MC1")
        assert len(workers) == 18
        for h in workers:
            assert h.proxy_jump == "g2gateway01.fnal.gov"
            assert h.proxy_user == "mu2eshift"

    @pytest.mark.parametrize("user", ["default", "mu2edaq", "mu2eshift", "mu2ecalo", "mu2edcs", "mu2etrk"])
    def test_jump_login_independent_of_destination(self, cfg, user):
        """!
        @brief The -J login is mu2eshift for every destination account.
        @param user  Destination account from the group's user list.
        """
        h = _hosts(cfg, "Farm MC1")[0]
        dest = CURRENT_USER if user == "default" else user
        assert h.ssh_command(user) == [
            "ssh", "-J", "mu2eshift@g2gateway01.fnal.gov", "-l", dest, h.hostname,
        ]

    def test_tunnel_uses_same_jump(self, cfg):
        """!
        @brief Port-forward tunnels use the same jump login.
        """
        h = _hosts(cfg, "Farm MC1")[0]
        cmd = h.tunnel_command("mu2etrk", 15000, 5900)
        assert cmd[cmd.index("-J") + 1] == "mu2eshift@g2gateway01.fnal.gov"


class TestMC1ControlRoomUnchanged:
    """!
    @brief The MC-1 consoles stay behind mu2egateway01 (2026-10-29 survey).
    """

    def test_route(self, cfg):
        """!
        @brief mu2e-mc1-cr-01..04 jump via mu2egateway01 with no proxy_user.
        """
        consoles = _hosts(cfg, "MC1 Control Room")
        assert [h.hostname for h in consoles] == [
            f"mu2e-mc1-cr-0{n}.fnal.gov" for n in range(1, 5)
        ]
        for h in consoles:
            assert h.proxy_jump == "mu2egateway01.fnal.gov"
            assert h.proxy_user is None
