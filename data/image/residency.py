"""Reuse immutable host weights while allowing only one component on CUDA."""
import sys
sys.dont_write_bytecode = True
import torch


class HostComponent:
    """Move registered/plain tensors while preserving shared storage and views.

    Module.to() alone misses plain GemLite tensors and can duplicate storage
    shared by distinct Parameter objects, including the native tied LM head.
    These components are immutable eval models, never training modules.
    """
    def __init__(self, module, packed_type):
        self.module = module.requires_grad_(False).eval()
        self.packed_type = packed_type
        self.modules = tuple(module.modules())
        self.plain = [(owner, name) for owner in self.modules
                      for name, value in tuple(vars(owner).items())
                      if isinstance(value, torch.Tensor)]
        self.host_slots = None
        self.host_bytes = 0
        self.active = True

    def _set_device_metadata(self, device):
        for owner in self.modules:
            if isinstance(owner, self.packed_type):
                owner.device = torch.device(device)

    def _snapshot(self):
        slots = []
        for owner in self.modules:
            for name, value in owner._parameters.items():
                if value is not None:
                    slots.append((owner, name, value.detach(), 'parameter'))
            for name, value in owner._buffers.items():
                if value is not None:
                    slots.append((owner, name, value.detach(), 'buffer'))
        slots.extend((owner, name, getattr(owner, name).detach(), 'plain')
                     for owner, name in self.plain)
        return slots

    @staticmethod
    def _restore(slots):
        for owner, name, value, kind in slots:
            if kind == 'parameter':
                owner._parameters[name].data = value
            elif kind == 'buffer':
                owner._buffers[name] = value
            else:
                setattr(owner, name, value)

    @classmethod
    def _transfer(cls, slots, device):
        storages = {}
        moved = []
        for owner, name, value, kind in slots:
            if value.layout != torch.strided:
                raise ValueError('Host image cache requires strided tensor storage')
            storage = value.untyped_storage()
            key = (value.device, storage.data_ptr(), storage.nbytes(), value.dtype)
            if key not in storages:
                elements = storage.nbytes() // value.element_size()
                whole = value.as_strided((elements,), (1,), storage_offset=0)
                storages[key] = whole.to(device)
            view = storages[key].as_strided(value.shape, value.stride(),
                                           storage_offset=value.storage_offset())
            moved.append((owner, name, view, kind))
        cls._restore(moved)
        return moved

    def onload(self):
        if self.active:
            raise RuntimeError('Image component is already active')
        self.active = True
        try:
            self._transfer(self.host_slots, 'cuda:0')
            self._set_device_metadata('cuda:0')
        except BaseException:
            self.offload()
            raise
        return self.module

    def offload(self):
        if not self.active:
            raise RuntimeError('Image component is already offloaded')
        torch.cuda.synchronize()
        if self.host_slots is None:
            self.host_slots = self._transfer(self._snapshot(), 'cpu')
            storages = {value.untyped_storage().data_ptr(): value.untyped_storage().nbytes()
                        for _, _, value, _ in self.host_slots}
            self.host_bytes = sum(storages.values())
        else:
            self._restore(self.host_slots)
        self._set_device_metadata('cpu')
        self.active = False
