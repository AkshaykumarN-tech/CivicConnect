import test from 'node:test'
import assert from 'node:assert/strict'
import {checkReport} from '../start-ml.mjs'

const result = (support, accuracy) => ({metrics:{accuracy, 'macro avg':{support}}})
test('accept complete held-out evaluations', () => {
  checkReport({department:result(72,0.5),duplicates:result(144,0.5)})
})
test('reject partial, failed or invalid inference reports', () => {
  for (const duplicates of [undefined, {unavailable:'RuntimeError'}, result(143,1), result(144,NaN)]) {
    assert.throws(() => checkReport({department:result(72,1),duplicates}))
  }
})
