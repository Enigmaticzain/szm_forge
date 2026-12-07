"""Parser and failure controls only; these do not validate external engines."""
import unittest
from unittest.mock import patch
from scripts import verify_external_solvers as verifier

MESH = '''$Nodes
4
1 0 0 0
2 1 0 0
3 0 1 0
4 0 0 1
$EndNodes
$Elements
1
1 4 0 1 2 3 4
$EndElements
'''


class ParserTests(unittest.TestCase):
    def test_tetrahedron(self):
        volume, count = verifier.mesh_volume(MESH)
        self.assertAlmostEqual(volume, 1 / 6)
        self.assertEqual(count, 1)
        with self.assertRaises(ValueError):
            verifier.mesh_volume(MESH.replace('4 0 0 1', '4 0 0 0'))
        with self.assertRaises(ValueError):
            verifier.mesh_volume(MESH.replace('1 4 0 1 2 3 4', '1 2 0 1 2 3'))

    def test_calculix_table(self):
        text = ''' forces (fx,fy,fz) for set X1 and time 0.1000000E+01

 2 5.0E+07 0 0
 3 5.0E+07 0 0
 6 5.0E+07 0 0
 7 5.0E+07 0 0

'''
        self.assertEqual(verifier.force_from_dat(text), 2e8)
        with self.assertRaises(ValueError):
            verifier.force_from_dat(text.replace(' 7 5.0E+07 0 0\n', ''))

    def test_ngspice(self):
        self.assertAlmostEqual(verifier.voltage_from_output('v(out) = 6.666667e+00'), 20/3, places=6)
        with self.assertRaises(ValueError):
            verifier.voltage_from_output('error')

    def test_missing_required(self):
        with patch.object(verifier.shutil, 'which', return_value=None), patch('sys.argv', ['verify', '--require-all']):
            self.assertEqual(verifier.main(), 1)


if __name__ == '__main__':
    unittest.main()
