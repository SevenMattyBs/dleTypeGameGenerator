import { useState, useMemo } from 'react';
import { getColumnFilterOptions, applyFilters } from '../utils/attributeGameLogic';
import './DataFilters.css';

export default function DataFilters({ columns, data, activeFilters, onApply, onClose }) {
  // Local draft filters state
  const [draftFilters, setDraftFilters] = useState(() => ({ ...activeFilters }));
  // Local search query per column for quick filtering through long lists of values
  const [columnSearch, setColumnSearch] = useState({});

  // Compute filter options for each column from the full dataset
  const filterOptionsByCol = useMemo(() => {
    const map = {};
    (columns || []).forEach((col) => {
      const type = col.dataType || col.data_type;
      if (type !== 'ordered_string' && type !== 'orderedString') {
        map[col.data_path] = getColumnFilterOptions(data, col);
      }
    });
    return map;
  }, [columns, data]);

  // Dynamically calculate how many items match the current draft filters
  const matchedCount = useMemo(() => {
    return applyFilters(data, columns, draftFilters).length;
  }, [data, columns, draftFilters]);

  const handleToggleValue = (path, type, value) => {
    setDraftFilters((prev) => {
      const current = prev[path]?.selectedValues || [];
      const isSelected = current.includes(value);
      const updated = isSelected
        ? current.filter((v) => v !== value)
        : [...current, value];

      if (updated.length === 0) {
        const next = { ...prev };
        delete next[path];
        return next;
      }

      return {
        ...prev,
        [path]: { type, selectedValues: updated },
      };
    });
  };

  const handleSelectAll = (path, type, allValues) => {
    setDraftFilters((prev) => ({
      ...prev,
      [path]: {
        type,
        selectedValues: allValues.map((v) => v.value),
      },
    }));
  };

  const handleClearColumn = (path) => {
    setDraftFilters((prev) => {
      const next = { ...prev };
      delete next[path];
      return next;
    });
  };

  const handleRangeChange = (path, type, field, value) => {
    setDraftFilters((prev) => {
      const current = prev[path] || { type, min: '', max: '' };
      const nextFilter = {
        ...current,
        type,
        [field]: value,
      };

      if (!nextFilter.min && !nextFilter.max) {
        const next = { ...prev };
        delete next[path];
        return next;
      }

      return {
        ...prev,
        [path]: nextFilter,
      };
    });
  };

  const handleClearAll = () => {
    setDraftFilters({});
  };

  const handleApply = () => {
    if (matchedCount > 0) {
      onApply(draftFilters);
    }
  };

  return (
    <div className="data-filters-container">
      <div className="data-filters-header">
        <div className="data-filters-title-group">
          <h3 className="data-filters-title">Data Filters</h3>
          <span className={`data-filters-match-badge ${matchedCount === 0 ? 'warning' : ''}`}>
            {matchedCount === 0
              ? '0 matching items (Adjust filters)'
              : `Showing ${matchedCount} of ${data.length} items`}
          </span>
        </div>

        <div className="data-filters-actions">
          <button
            type="button"
            className="btn-filter-apply"
            onClick={handleApply}
            disabled={matchedCount === 0}
          >
            Apply Filters ({matchedCount})
          </button>
          <button
            type="button"
            className="btn-filter-clear"
            onClick={handleClearAll}
          >
            Clear All
          </button>
          {onClose && (
            <button
              type="button"
              className="btn-filter-close"
              onClick={onClose}
              title="Close filter panel"
            >
              ✕ Close
            </button>
          )}
        </div>
      </div>

      <div className="data-filters-grid">
        {(columns || []).map((col) => {
          const type = col.dataType || col.data_type;
          // Skip ordered_string as specified
          if (type === 'ordered_string' || type === 'orderedString') {
            return null;
          }

          const options = filterOptionsByCol[col.data_path];
          if (!options) return null;

          const activeColFilter = draftFilters[col.data_path];

          if (type === 'string' || type === 'array') {
            const selectedValues = activeColFilter?.selectedValues || [];
            const search = (columnSearch[col.data_path] || '').toLowerCase();
            const filteredOptions = (options.values || []).filter((item) =>
              item.value.toLowerCase().includes(search)
            );

            return (
              <div key={col.data_path} className="filter-card">
                <div className="filter-card-header">
                  <span className="filter-col-title">{col.column_title}</span>
                  <span className="filter-type-badge">{type}</span>
                </div>

                <div className="filter-subhead">
                  <span>
                    {selectedValues.length === 0
                      ? 'All items included'
                      : `${selectedValues.length} selected`}
                  </span>
                  <div style={{ display: 'flex', gap: '8px' }}>
                    {selectedValues.length < (options.values || []).length && (
                      <button
                        type="button"
                        className="filter-link-btn"
                        onClick={() => handleSelectAll(col.data_path, type, options.values || [])}
                      >
                        All
                      </button>
                    )}
                    {selectedValues.length > 0 && (
                      <button
                        type="button"
                        className="filter-link-btn"
                        onClick={() => handleClearColumn(col.data_path)}
                      >
                        Clear
                      </button>
                    )}
                  </div>
                </div>

                {(options.values || []).length > 6 && (
                  <input
                    type="text"
                    className="filter-search-input"
                    placeholder={`Search ${options.values.length} values...`}
                    value={columnSearch[col.data_path] || ''}
                    onChange={(e) =>
                      setColumnSearch((prev) => ({
                        ...prev,
                        [col.data_path]: e.target.value,
                      }))
                    }
                  />
                )}

                <div className="filter-scroll-list">
                  {filteredOptions.length === 0 ? (
                    <div style={{ padding: '8px', fontSize: '12px', color: 'var(--text)' }}>
                      No matching values
                    </div>
                  ) : (
                    filteredOptions.map((opt) => {
                      const isChecked = selectedValues.includes(opt.value);
                      return (
                        <label key={opt.value} className="filter-scroll-item">
                          <input
                            type="checkbox"
                            checked={isChecked}
                            onChange={() => handleToggleValue(col.data_path, type, opt.value)}
                          />
                          <span className="filter-item-label" title={opt.value}>
                            {opt.value}
                          </span>
                          <span className="filter-item-count">({opt.count})</span>
                        </label>
                      );
                    })
                  )}
                </div>
              </div>
            );
          }

          if (type === 'number') {
            const minVal = activeColFilter?.min ?? '';
            const maxVal = activeColFilter?.max ?? '';

            return (
              <div key={col.data_path} className="filter-card">
                <div className="filter-card-header">
                  <span className="filter-col-title">{col.column_title}</span>
                  <span className="filter-type-badge">Number</span>
                </div>

                <div className="filter-subhead">
                  <span>
                    Range: {options.min !== '' ? options.min : '—'} to{' '}
                    {options.max !== '' ? options.max : '—'}
                  </span>
                  {(minVal !== '' || maxVal !== '') && (
                    <button
                      type="button"
                      className="filter-link-btn"
                      onClick={() => handleClearColumn(col.data_path)}
                    >
                      Clear
                    </button>
                  )}
                </div>

                <div className="filter-range-inputs">
                  <div className="filter-range-field">
                    <span className="filter-range-label">Min</span>
                    <input
                      type="number"
                      className="filter-input"
                      placeholder={options.min !== '' ? String(options.min) : ''}
                      value={minVal}
                      onChange={(e) =>
                        handleRangeChange(col.data_path, type, 'min', e.target.value)
                      }
                    />
                  </div>
                  <div className="filter-range-field">
                    <span className="filter-range-label">Max</span>
                    <input
                      type="number"
                      className="filter-input"
                      placeholder={options.max !== '' ? String(options.max) : ''}
                      value={maxVal}
                      onChange={(e) =>
                        handleRangeChange(col.data_path, type, 'max', e.target.value)
                      }
                    />
                  </div>
                </div>
              </div>
            );
          }

          if (type === 'date') {
            const minVal = activeColFilter?.min ?? '';
            const maxVal = activeColFilter?.max ?? '';

            return (
              <div key={col.data_path} className="filter-card">
                <div className="filter-card-header">
                  <span className="filter-col-title">{col.column_title}</span>
                  <span className="filter-type-badge">Date</span>
                </div>

                <div className="filter-subhead">
                  <span>From earliest to latest</span>
                  {(minVal !== '' || maxVal !== '') && (
                    <button
                      type="button"
                      className="filter-link-btn"
                      onClick={() => handleClearColumn(col.data_path)}
                    >
                      Clear
                    </button>
                  )}
                </div>

                <div className="filter-range-inputs">
                  <div className="filter-range-field">
                    <span className="filter-range-label">From</span>
                    <input
                      type="date"
                      className="filter-input"
                      value={minVal}
                      onChange={(e) =>
                        handleRangeChange(col.data_path, type, 'min', e.target.value)
                      }
                    />
                  </div>
                  <div className="filter-range-field">
                    <span className="filter-range-label">To</span>
                    <input
                      type="date"
                      className="filter-input"
                      value={maxVal}
                      onChange={(e) =>
                        handleRangeChange(col.data_path, type, 'max', e.target.value)
                      }
                    />
                  </div>
                </div>
              </div>
            );
          }

          return null;
        })}
      </div>
    </div>
  );
}
