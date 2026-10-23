#!/usr/bin/env -S python3 -B
"""Real CUDA round trips for tied parameters, buffers and plain packed tensors."""
import sys
sys.dont_write_bytecode = True
from pathlib import Path
import unittest
from unittest.mock import patch

sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'data/image'))
try:
    import torch
    from residency import HostComponent
except ImportError:
    torch = None


@unittest.skipUnless(torch is not None and torch.cuda.is_available(), 'Requires the image Python runtime and real CUDA')
class HostResidency(unittest.TestCase):
    def model(self):
        class Packed(torch.nn.Module):
            def __init__(self):
                super().__init__()
                self.W_q=torch.arange(16,device='cuda:0',dtype=torch.float32).reshape(4,4)/100
                self.device=torch.device('cuda:0')
            def forward(self,x):return x@self.W_q
        class Toy(torch.nn.Module):
            def __init__(self):
                super().__init__()
                self.left=torch.nn.Linear(4,4,bias=False)
                self.right=torch.nn.Linear(4,4,bias=False)
                self.right.weight=self.left.weight
                self.register_buffer('offset',torch.arange(4,dtype=torch.float32))
                self.register_buffer('offset_view',self.offset[1:])
                self.packed=Packed()
            def forward(self,x):return self.right(self.left(x))+self.packed(x)+self.offset
        torch.manual_seed(17)
        model=Toy().to('cuda:0').eval()
        model.offset_view=model.offset[1:]
        return model,Packed

    def test_repeated_exact_roundtrips_and_no_copy_back(self):
        model,packed=self.model()
        component=HostComponent(model,packed)
        x=torch.arange(8,device='cuda:0',dtype=torch.float32).reshape(2,4)/10
        with torch.inference_mode():expected=model(x).clone()
        component.offload()
        self.assertEqual(model.packed.W_q.device.type,'cpu')
        self.assertEqual(model.packed.device.type,'cpu')
        self.assertIs(model.left.weight,model.right.weight)
        pointers=[value.data_ptr() for _,_,value,_ in component.host_slots]
        for _ in range(3):
            component.onload()
            self.assertEqual(model.packed.W_q.device.type,'cuda')
            self.assertEqual(model.packed.device.type,'cuda')
            with torch.inference_mode():self.assertTrue(torch.equal(model(x),expected))
            component.offload()
            self.assertEqual(pointers,[value.data_ptr() for _,_,value,_ in component.host_slots])
            self.assertEqual(model.offset.device.type,'cpu')
            self.assertEqual(model.left.weight.device.type,'cpu')
            self.assertIs(model.left.weight,model.right.weight)

    def test_distinct_parameters_with_shared_storage_and_buffer_views(self):
        model,packed=self.model()
        model.right.weight=torch.nn.Parameter(model.left.weight.detach(),requires_grad=False)
        self.assertIsNot(model.left.weight,model.right.weight)
        expected=model.offset_view.cpu().clone()
        component=HostComponent(model,packed)
        for _ in range(3):
            component.offload()
            self.assertEqual(model.left.weight.untyped_storage().data_ptr(),model.right.weight.untyped_storage().data_ptr())
            self.assertEqual(model.offset.untyped_storage().data_ptr(),model.offset_view.untyped_storage().data_ptr())
            self.assertTrue(torch.equal(model.offset_view,expected))
            self.assertEqual(model.offset_view.storage_offset(),1)
            component.onload()
            self.assertEqual(model.left.weight.untyped_storage().data_ptr(),model.right.weight.untyped_storage().data_ptr())
            self.assertEqual(model.offset.untyped_storage().data_ptr(),model.offset_view.untyped_storage().data_ptr())
        component.offload()

    def test_failed_onload_restores_host_state(self):
        model,packed=self.model();component=HostComponent(model,packed);component.offload()
        with patch.object(component,'_transfer',side_effect=RuntimeError('transfer failed')):
            with self.assertRaises(RuntimeError):component.onload()
        self.assertFalse(component.active)
        self.assertEqual(model.left.weight.device.type,'cpu')
        self.assertEqual(model.packed.W_q.device.type,'cpu')

    def test_state_guards(self):
        model,packed=self.model();component=HostComponent(model,packed)
        with self.assertRaises(RuntimeError):component.onload()
        component.offload()
        with self.assertRaises(RuntimeError):component.offload()


if __name__=='__main__':unittest.main()
