"""Select the connected iPhone without a machine-specific default UDID."""

from pymobiledevice3.lockdown import create_using_usbmux
from pymobiledevice3.usbmux import list_devices


async def select_iphone(udid=None):
    devices = await list_devices()
    if udid:
        matches = [device for device in devices if device.matches_udid(udid)]
        if not matches:
            raise RuntimeError(f'未找到 --udid {udid}；当前设备：'
                               + (', '.join(device.serial for device in devices) or '无'))
        chosen = next((device for device in matches if device.is_usb), matches[0])
    else:
        # The same phone can appear through USB and network. Prefer the USB
        # record and deduplicate before deciding whether selection is ambiguous.
        preferred = {}
        for device in devices:
            key = device.serial.replace('-', '').lower()
            if key not in preferred or device.is_usb:
                preferred[key] = device
        phones = []
        for device in preferred.values():
            service = await create_using_usbmux(serial=device.serial, autopair=False)
            try:
                if service.all_values.get('DeviceClass') == 'iPhone':
                    phones.append(device)
            finally:
                await service.close()
        if not phones:
            raise RuntimeError('没有发现已连接并信任的 iPhone；请解锁手机并连接 USB')
        usb_phones = [device for device in phones if device.is_usb]
        selectable = usb_phones or phones
        if len(selectable) != 1:
            raise RuntimeError('检测到多台 iPhone：'
                               + ', '.join(device.serial for device in selectable)
                               + '；请使用 --udid 指定')
        chosen = selectable[0]

    service = await create_using_usbmux(serial=chosen.serial, autopair=False)
    try:
        name = service.all_values.get('DeviceName') or 'iPhone'
        model = service.all_values.get('ProductType') or '未知型号'
        print(f'使用设备：{name}，{model}，iOS {service.product_version}，'
              f'{chosen.connection_type}，UDID {chosen.serial}', flush=True)
    finally:
        await service.close()
    return chosen.serial
