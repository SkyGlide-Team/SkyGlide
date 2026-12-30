'use strict';
const { contextBridge, ipcRenderer } = require('electron');

const CHANNELS = new Set([
  'state:get', 'settings:set', 'window:workspace', 'window:overlay', 'overlay:size', 'input:onset', 'command:submit',
  'task:approve', 'task:pause', 'task:resume', 'task:stop', 'task:cancel', 'task:clear', 'task:choose', 'task:reconcile', 'runs:list',
  'target:open', 'practice:reset', 'excel:pick', 'excel:output', 'teach:start', 'teach:open-workbook', 'teach:stop', 'teach:cancel', 'teach:pause', 'teach:frame',
  'recordings:list', 'recordings:get', 'recordings:delete', 'skills:save', 'skills:update', 'skills:remove', 'skills:reload', 'voice:transcribe',
  'live:start', 'live:audio', 'live:stop', 'desktop:output'
]);
const EVENTS = new Set(['state', 'navigate', 'focus-command', 'live-toggle', 'live-event']);

contextBridge.exposeInMainWorld('sky', {
  invoke: (channel, arg) => (CHANNELS.has(channel) ? ipcRenderer.invoke(channel, arg) : Promise.reject(new Error('unknown channel'))),
  on: (event, fn) => { if (EVENTS.has(event)) ipcRenderer.on(event, (_e, data) => fn(data)); }
});
