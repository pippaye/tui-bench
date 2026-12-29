local uv = vim.uv or vim.loop

local function esc(v)
  v = v == nil and '' or tostring(v)
  return v
    :gsub('&', '&amp;')
    :gsub('<', '&lt;')
    :gsub('>', '&gt;')
    :gsub('"', '&quot;')
    :gsub("'", '&apos;')
end

local function msg(v)
  if type(v) == 'string' then
    return v
  elseif v == nil then
    return ''
  end
  return vim.inspect(v)
end

local function get_elapsed_time(element)
  return element and element.duration or 0
end

local function parse_output_args(options)
  local args = options and options.arguments or {}
  local text = #args > 0 and table.concat(args, ',') or '{}'

  if vim.json and vim.json.decode then
    local ok, decoded = pcall(vim.json.decode, text)
    if ok and type(decoded) == 'table' then
      return decoded
    end
  end

  return {
    test_path = text:match('"test_path"%s*:%s*"([^"]+)"'),
    summary_file = text:match('"summary_file"%s*:%s*"([^"]+)"'),
  }
end

local function infer_busted_test_path()
  local test_file = os.getenv('TEST_FILE')
  if test_file and test_file ~= '' then
    return test_file
  end

  for i = #_G.arg, 1, -1 do
    local value = _G.arg[i]
    if type(value) == 'string' and value ~= '' and not value:match('^-') then
      if value:match('^test/') or value:match('/test/') then
        return value
      end
    end
  end

  return nil
end

local function slugify(value)
  value = value == nil and 'tests' or tostring(value)
  value = value:gsub('^%./', '')
  value = value:gsub('[^%w%.%-_]+', '_')
  value = value:gsub('^_+', ''):gsub('_+$', '')
  return value ~= '' and value or 'tests'
end

local function path_join(dir, name)
  return dir:gsub('/+$', '') .. '/' .. name
end

local function dirname(path)
  return path:match('^(.+)/[^/]+$')
end

local function mkdir_p(path)
  if not path or path == '' then
    return
  end

  local current = path:sub(1, 1) == '/' and '/' or ''
  for part in path:gmatch('[^/]+') do
    if current == '' then
      current = part
    elseif current == '/' then
      current = current .. part
    else
      current = current .. '/' .. part
    end

    local stat = uv.fs_stat(current)
    if not stat then
      assert(uv.fs_mkdir(current, 493)) -- 0755
    elseif stat.type ~= 'directory' then
      error(current .. ' exists and is not a directory')
    end
  end
end

local function resolve_output_path(output_args)
  local test_path = output_args.test_path or 'tests'
  local filename = slugify(test_path) .. '.xml'
  local dir = os.getenv('TEST_JUNIT_DIR')

  if dir and dir ~= '' then
    mkdir_p(dir)
    return path_join(dir, filename)
  end

  local path = os.getenv('TEST_JUNIT_FILE')
  if not path or path == '' then
    return nil
  end

  local stat = uv.fs_stat(path)
  if path:sub(-1) == '/' or path:sub(-1) == '\\' or (stat and stat.type == 'directory') then
    mkdir_p(path)
    return path_join(path, filename)
  end

  mkdir_p(dirname(path))
  return path
end

local function get_failure_text(failure)
  if not failure then
    return ''
  end

  local parts = {}
  if failure.randomseed then
    parts[#parts + 1] = 'Random seed: ' .. failure.randomseed
  end
  parts[#parts + 1] = msg(failure.message)
  if failure.traceback then
    parts[#parts + 1] = failure.traceback
  end
  if failure.trace and failure.trace.traceback then
    parts[#parts + 1] = failure.trace.traceback
  end

  return table.concat(parts, '\n')
end

local function count_suite_status(suite)
  local counts = {
    tests = #suite.tests,
    failures = 0,
    errors = 0,
    skipped = 0,
  }

  for _, test in ipairs(suite.tests) do
    if test.status == 'failure' then
      counts.failures = counts.failures + 1
    elseif test.status == 'error' then
      counts.errors = counts.errors + 1
    elseif test.status == 'pending' then
      counts.skipped = counts.skipped + 1
    end
  end

  return counts
end

local function count_all_status(suites)
  local counts = {
    tests = 0,
    failures = 0,
    errors = 0,
    skipped = 0,
  }

  for _, suite in ipairs(suites) do
    local suite_counts = count_suite_status(suite)
    counts.tests = counts.tests + suite_counts.tests
    counts.failures = counts.failures + suite_counts.failures
    counts.errors = counts.errors + suite_counts.errors
    counts.skipped = counts.skipped + suite_counts.skipped
  end

  return counts
end

local function write_junit(suites, duration, output_args, totals)
  local path = resolve_output_path(output_args)
  if not path then
    return
  end

  local f = assert(io.open(path, 'w'))
  totals = totals or count_all_status(suites)

  f:write('<?xml version="1.0" encoding="UTF-8"?>\n')
  f:write(
    ('<testsuites tests="%d" failures="%d" errors="%d" skipped="%d" time="%.6f">\n'):format(
      totals.tests,
      totals.failures,
      totals.errors,
      totals.skipped,
      duration or 0
    )
  )

  for _, suite in ipairs(suites) do
    local suite_counts = count_suite_status(suite)

    f:write(
      ('  <testsuite name="%s" tests="%d" failures="%d" errors="%d" skipped="%d" time="%.6f">\n'):format(
        esc(suite.name),
        suite_counts.tests,
        suite_counts.failures,
        suite_counts.errors,
        suite_counts.skipped,
        suite.duration or 0
      )
    )

    for _, test in ipairs(suite.tests) do
      local trace = test.element and test.element.trace or test.trace
      local classname = suite.name
      if trace and trace.short_src then
        local short_src = trace.short_src
        if short_src:match('^test/') then
          classname = short_src
        elseif short_src:match('/test/') then
          classname = 'test/' .. short_src:match('/test/(.+)$')
        end
        if vim.fs and vim.fs.normalize then
          classname = vim.fs.normalize(classname)
        end
      end

      f:write(
        ('    <testcase classname="%s" name="%s" time="%.6f">\n'):format(
          esc(classname),
          esc(test.name),
          test.duration or 0
        )
      )

      if test.status == 'pending' then
        f:write(('      <skipped message="%s"/>\n'):format(esc(msg(test.message))))
      elseif test.status == 'failure' or test.status == 'error' then
        local tag = test.status == 'failure' and 'failure' or 'error'
        local text = get_failure_text(test.failure)
        f:write(
          ('      <%s message="%s">%s</%s>\n'):format(
            tag,
            esc(msg(test.failure and test.failure.message or '')),
            esc(text),
            tag
          )
        )
      end

      f:write('    </testcase>\n')
    end

    f:write('  </testsuite>\n')
  end

  f:write('</testsuites>\n')
  f:close()
end

local function busted_reporter(options)
  local NvimReporter = require('test.busted.outputHandlers.nvim')
  local busted = require('busted')
  local handler = NvimReporter(options)
  local output_args = parse_output_args(options)
  output_args.test_path = output_args.test_path or infer_busted_test_path()
  local suites = {}
  local current

  local function suite_reset()
    suites = {}
    current = nil
    return nil, true
  end

  local function file_start(file)
    current = {
      name = file.name,
      duration = 0,
      tests = {},
    }
    suites[#suites + 1] = current
    return nil, true
  end

  local function file_end(file)
    if current then
      current.duration = get_elapsed_time(file)
    end
    return nil, true
  end

  local function test_end(element, _parent, status, debug)
    if current then
      local failure
      if status == 'failure' then
        failure = handler.failures[#handler.failures]
      elseif status == 'error' then
        failure = handler.errors[#handler.errors]
      elseif status == 'pending' then
        failure = handler.pendings[#handler.pendings]
      end

      current.tests[#current.tests + 1] = {
        name = handler.getFullName(element),
        status = status,
        duration = get_elapsed_time(element),
        message = failure and failure.message or element.message,
        trace = debug or element.trace,
        element = element,
        failure = failure,
      }
    end

    return nil, true
  end

  local function suite_end(suite, _count, _total)
    write_junit(suites, get_elapsed_time(suite), output_args, {
      tests = handler.successesCount + handler.pendingsCount + handler.failuresCount + handler.errorsCount,
      failures = handler.failuresCount,
      errors = handler.errorsCount,
      skipped = handler.pendingsCount,
    })
    return nil, true
  end

  busted.subscribe({ 'suite', 'reset' }, suite_reset)
  busted.subscribe({ 'file', 'start' }, file_start)
  busted.subscribe({ 'file', 'end' }, file_end)
  busted.subscribe({ 'test', 'end' }, test_end, { predicate = handler.cancelOnPending })
  busted.subscribe({ 'suite', 'end' }, suite_end)

  return handler
end

local function harness_reporter()
  local BaseReporter = require('test.reporter')
  local Reporter = {}
  Reporter.__index = Reporter

  function Reporter.new(opts)
    local base = BaseReporter.new(opts)
    local self = setmetatable({
      base = base,
      opts = opts,
      suites = {},
      current = nil,
    }, Reporter)
    return self
  end

  function Reporter:suite_start(repeat_index, repeat_count)
    self.suites = {}
    self.current = nil
    return self.base:suite_start(repeat_index, repeat_count)
  end

  function Reporter:file_start(file)
    self.current = {
      name = file.name,
      duration = 0,
      tests = {},
    }
    self.suites[#self.suites + 1] = self.current
    return self.base:file_start(file)
  end

  function Reporter:test_start(name)
    return self.base:test_start(name)
  end

  function Reporter:test_end(record)
    if self.current then
      self.current.tests[#self.current.tests + 1] = {
        name = record.name,
        status = record.status,
        duration = get_elapsed_time(record),
        message = record.message,
        trace = record.trace,
        failure = record,
      }
    end

    return self.base:test_end(record)
  end

  function Reporter:file_end(file, test_count)
    if self.current then
      self.current.duration = get_elapsed_time(file)
    end
    return self.base:file_end(file, test_count)
  end

  function Reporter:suite_end(duration, run_summary, failure_output)
    write_junit(self.suites, duration, { test_path = table.concat(self.opts.paths or { 'tests' }, '_') })

    return self.base:suite_end(duration, run_summary, failure_output)
  end

  return Reporter
end

if package.loaded['test.harness'] then
  return harness_reporter()
end

return busted_reporter
