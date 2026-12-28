"""Testes das Fases 4 e 5: estados de dispositivo, HardwareRegistry e periféricos simulados."""
import pytest

from hardware.communication.serial_manager import list_serial_ports
from hardware.peripherals import (
    GenericTemperatureDriver,
    SimulatedDFPlayer,
    SimulatedMPU6050,
    SimulatedTCA9548A,
    build_inventory_registry,
)
from hardware.registry import DeviceDescriptor, DeviceState, HardwareRegistry


def test_hardware_registry_lifecycle():
    reg = HardwareRegistry()
    reg.register(DeviceDescriptor(
        name="temp",
        device_type="sensor",
        state=DeviceState.DISCONNECTED,
        capabilities=("temperature",),
        operations=("temperature.read",),
    ))
    reg.update_state("temp", DeviceState.SIMULATED, simulated=True)
    reg.record_reading("temp", {"celsius": 23.5, "unit": "C"})
    desc = reg.get("temp")
    assert desc is not None
    assert desc.state == DeviceState.SIMULATED
    assert desc.simulated is True
    assert desc.last_reading == {"celsius": 23.5, "unit": "C"}
    assert desc.last_update is not None
    data = reg.to_dicts()
    assert data[0]["name"] == "temp"
    assert data[0]["state"] == "simulated"


def test_inventory_registry_distingue_simulado_e_desconectado():
    real_reg = build_inventory_registry(None, simulated=False)
    sim_reg = build_inventory_registry(None, simulated=True)
    assert real_reg.get("esp32_main").state == DeviceState.DISCONNECTED
    assert real_reg.get("esp32_main").simulated is False
    assert sim_reg.get("esp32_main").state == DeviceState.SIMULATED
    assert sim_reg.get("esp32_main").simulated is True
    assert real_reg.get("mpu6050") is not None
    assert real_reg.get("tca9548a") is not None
    assert real_reg.get("dfplayer_mini") is not None


def test_perifericos_simulados_e_validacao():
    imu = SimulatedMPU6050()
    reading = imu.read_dict()
    assert reading["simulated"] is True
    assert reading["calibrated"] is False

    player = SimulatedDFPlayer()
    player.play_track(1)
    assert player.playing_track == 1
    player.stop()
    assert player.playing_track is None
    with pytest.raises(ValueError):
        player.play_track(0)

    mux = SimulatedTCA9548A()
    mux.select_channel(3)
    assert mux.active_channel == 3
    with pytest.raises(ValueError):
        mux.select_channel(8)

    temp = GenericTemperatureDriver(None)
    with pytest.raises(RuntimeError):
        temp.read_dict()


def test_list_serial_ports_nao_quebra_sem_hardware():
    ports = list_serial_ports()
    assert isinstance(ports, list)
    for item in ports:
        assert {"device", "description", "vid", "pid", "esp32_likely"} <= set(item.keys())
