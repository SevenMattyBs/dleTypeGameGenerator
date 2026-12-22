import test from 'node:test';
import assert from 'node:assert/strict';
import {
  resolvePath,
  getColumnFilterOptions,
  applyFilters,
  evaluateGuess,
} from './attributeGameLogic.js';

const mockData = [
  {
    title: 'Character Alpha',
    attributes: {
      Lineage: 'Numen',
      Tags: ['Warrior', 'Magic'],
      Power: 85,
      ReleaseDate: '2022-01-15',
    },
  },
  {
    title: 'Character Beta',
    attributes: {
      Lineage: 'Human',
      Tags: ['Warrior'],
      Power: 40,
      ReleaseDate: '2020-05-10',
    },
  },
  {
    title: 'Character Gamma',
    attributes: {
      Lineage: 'Numen',
      Tags: ['Magic', 'Support'],
      Power: 60,
      ReleaseDate: '2023-08-20',
    },
  },
];

const mockColumns = [
  { column_title: 'Lineage', data_path: 'attributes/Lineage', data_type: 'string' },
  { column_title: 'Tags', data_path: 'attributes/Tags', data_type: 'array' },
  { column_title: 'Power', data_path: 'attributes/Power', data_type: 'number' },
  { column_title: 'Release Date', data_path: 'attributes/ReleaseDate', data_type: 'date' },
];

test('resolvePath handles flat and nested paths', () => {
  const item = { flat: 'value1', nested: { deep: 'value2' } };
  assert.equal(resolvePath(item, 'flat'), 'value1');
  assert.equal(resolvePath(item, 'nested/deep'), 'value2');
  assert.equal(resolvePath(item, 'missing'), undefined);
});

test('getColumnFilterOptions extracts unique values and ranges', () => {
  // String column
  const stringOpts = getColumnFilterOptions(mockData, mockColumns[0]);
  assert.equal(stringOpts.type, 'string');
  assert.deepEqual(stringOpts.values, [
    { value: 'Human', count: 1 },
    { value: 'Numen', count: 2 },
  ]);

  // Array column
  const arrayOpts = getColumnFilterOptions(mockData, mockColumns[1]);
  assert.equal(arrayOpts.type, 'array');
  assert.deepEqual(arrayOpts.values, [
    { value: 'Magic', count: 2 },
    { value: 'Support', count: 1 },
    { value: 'Warrior', count: 2 },
  ]);

  // Number column
  const numberOpts = getColumnFilterOptions(mockData, mockColumns[2]);
  assert.equal(numberOpts.type, 'number');
  assert.equal(numberOpts.min, 40);
  assert.equal(numberOpts.max, 85);

  // Date column
  const dateOpts = getColumnFilterOptions(mockData, mockColumns[3]);
  assert.equal(dateOpts.type, 'date');
  assert.equal(dateOpts.min, '2020-05-10');
  assert.equal(dateOpts.max, '2023-08-20');
});

test('applyFilters with empty filters returns full dataset', () => {
  const result = applyFilters(mockData, mockColumns, {});
  assert.equal(result.length, 3);
});

test('applyFilters filters by string multi-select', () => {
  const filtered = applyFilters(mockData, mockColumns, {
    'attributes/Lineage': { type: 'string', selectedValues: ['Human'] },
  });
  assert.equal(filtered.length, 1);
  assert.equal(filtered[0].title, 'Character Beta');

  const multiple = applyFilters(mockData, mockColumns, {
    'attributes/Lineage': { type: 'string', selectedValues: ['Human', 'Numen'] },
  });
  assert.equal(multiple.length, 3);
});

test('applyFilters filters by array multi-select', () => {
  const filtered = applyFilters(mockData, mockColumns, {
    'attributes/Tags': { type: 'array', selectedValues: ['Support'] },
  });
  assert.equal(filtered.length, 1);
  assert.equal(filtered[0].title, 'Character Gamma');
});

test('applyFilters filters by number bounds', () => {
  const filtered = applyFilters(mockData, mockColumns, {
    'attributes/Power': { type: 'number', min: '50', max: '80' },
  });
  assert.equal(filtered.length, 1);
  assert.equal(filtered[0].title, 'Character Gamma');
});

test('applyFilters filters by date bounds', () => {
  const filtered = applyFilters(mockData, mockColumns, {
    'attributes/ReleaseDate': { type: 'date', min: '2021-01-01', max: '2022-12-31' },
  });
  assert.equal(filtered.length, 1);
  assert.equal(filtered[0].title, 'Character Alpha');
});

test('applyFilters handles combined filters', () => {
  const filtered = applyFilters(mockData, mockColumns, {
    'attributes/Lineage': { type: 'string', selectedValues: ['Numen'] },
    'attributes/Tags': { type: 'array', selectedValues: ['Warrior'] },
  });
  assert.equal(filtered.length, 1);
  assert.equal(filtered[0].title, 'Character Alpha');
});

test('evaluateGuess still functions as expected', () => {
  const guess = mockData[0];
  const target = mockData[0];
  const evaluation = evaluateGuess(guess, target, mockColumns);
  assert.equal(evaluation.length, 4);
  assert.ok(evaluation.every((e) => e.status === 'correct'));
});
