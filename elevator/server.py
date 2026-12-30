import asyncio

from pymodbus.server import ModbusTcpServer
from pymodbus.datastore import (
    ModbusDeviceContext,
    ModbusServerContext,
    ModbusSequentialDataBlock
)


HOST = "192.168.0.27"
PORT = 5020


device = ModbusDeviceContext(
    co=ModbusSequentialDataBlock(1, [0] * 100),
    hr=ModbusSequentialDataBlock(1, [0] * 100),
)

context = ModbusServerContext(
    devices=device,
    single=True
)

current_floor = 1


# Coil 값 쓰기
async def set_coil(server, address, values):
    await server.async_setValues(
        device_id=0,
        func_code=5,
        address=address,
        values=values
    )


# Holding Register 값 쓰기
async def set_register(server, address, values):
    await server.async_setValues(
        device_id=0,
        func_code=6,
        address=address,
        values=values
    )


# 문 열고 닫기
async def door_open_close(server):

    await set_coil(server, 4, [True])
    print(">> 문 열림")

    await asyncio.sleep(2)

    await set_coil(server, 4, [False])
    print(">> 문 닫힘")


# 한 층 이동
async def move_one_floor(server, next_floor):

    global current_floor

    start_floor = current_floor

    # 상승
    if next_floor > start_floor:
        await set_coil(server, 5, [True, False])
        print(">> 모터 정방향")

    # 하강
    else:
        await set_coil(server, 5, [False, True])
        print(">> 모터 역방향")


    print(f">> {start_floor}층 → {next_floor}층 이동")


    # 한 층 이동
    for step in range(1, 31):

        position = start_floor + (
            (next_floor - start_floor) * step / 30
        )

        await set_register(
            server,
            1,
            [int(position * 100)]
        )

        await asyncio.sleep(0.1)


    current_floor = next_floor

    await set_register(
        server,
        0,
        [current_floor]
    )

    print(f">> {current_floor}층 도착")


# 호출 확인
async def get_calls(server):

    return await server.async_getValues(
        device_id=0,
        func_code=1,
        address=0,
        count=4
    )


# 엘리베이터 이동
async def move_elevator(server, target_floor, call_address):

    global current_floor


    # =========================
    # 상승
    # =========================
    if target_floor > current_floor:

        while current_floor < target_floor:

            next_floor = current_floor + 1

            await move_one_floor(
                server,
                next_floor
            )


            # 호출 상태 다시 확인
            calls = await get_calls(server)


            # 2층에 도착했을 때
            if current_floor == 2:

                # 2층 상승 호출이 있으면 정차
                if calls[1]:

                    await set_coil(
                        server,
                        5,
                        [False, False]
                    )

                    await set_coil(
                        server,
                        1,
                        [False]
                    )

                    print(">> 2층 상승 호출 정차")

                    await door_open_close(server)


    # =========================
    # 하강
    # =========================
    elif target_floor < current_floor:

        while current_floor > target_floor:

            next_floor = current_floor - 1

            await move_one_floor(
                server,
                next_floor
            )


            # 호출 상태 다시 확인
            calls = await get_calls(server)


            # 2층에 도착했을 때
            if current_floor == 2:

                # 2층 하강 호출이 있으면 정차
                if calls[2]:

                    await set_coil(
                        server,
                        5,
                        [False, False]
                    )

                    await set_coil(
                        server,
                        2,
                        [False]
                    )

                    print(">> 2층 하강 호출 정차")

                    await door_open_close(server)


    # 목적층 도착
    await set_coil(
        server,
        5,
        [False, False]
    )

    print(f">> 최종 목적지 {current_floor}층")


    # 처음 눌렀던 호출 OFF
    await set_coil(
        server,
        call_address,
        [False]
    )


    # 목적층에서 문 열고 닫기
    await door_open_close(server)


# 엘리베이터 제어
async def elevator_control(server):

    # 초기화
    await set_coil(
        server,
        0,
        [False] * 7
    )

    await set_register(
        server,
        0,
        [1, 100]
    )


    print("현재층 : 1F")
    print("호출 대기 중...")


    # Coil 주소 : 목적층
    call_floor = {
        0: 1,
        1: 2,
        2: 2,
        3: 3
    }


    while True:

        calls = await get_calls(server)


        for address, target_floor in call_floor.items():

            if calls[address]:

                await move_elevator(
                    server,
                    target_floor,
                    address
                )

                break


        await asyncio.sleep(0.1)


async def main():

    server = ModbusTcpServer(
        context=context,
        address=(HOST, PORT)
    )

    asyncio.create_task(
        elevator_control(server)
    )

    await server.serve_forever()


asyncio.run(main())