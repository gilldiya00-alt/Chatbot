
const $ = (id) => document.getElementById(id);

let activeId = null;
let conversations = [];
let busy = false;

let availableModels = [];
let defaultModel = null;


// ==================================================
// API HELPER
// ==================================================

const api = async (url, options = {}) => {
    const response = await fetch('/chatbot' + url, options);
    const type = response.headers.get('content-type') || '';

    if (!response.ok) {
        let detail = 'Request failed';

        try {
            const errorData = await response.json();
            detail = errorData.detail || detail;
        } catch {}

        throw new Error(detail);
    }

    return type.includes('application/json')
        ? response.json()
        : response;
};


const json = (method, body) => ({
    method,
    headers: {
        'Content-Type': 'application/json'
    },
    body: JSON.stringify(body)
});


// ==================================================
// TOAST
// ==================================================

function toast(message) {
    $('headerTitle').textContent = message;

    setTimeout(() => {
        if (activeId) {
            const c = conversations.find(x => x.id === activeId);
            $('headerTitle').textContent = c?.title || 'Conversation';
        } else {
            $('headerTitle').textContent = 'New conversation';
        }
    }, 2200);
}


// ==================================================
// MODAL
// ==================================================

function modal(title, html) {
    $('modalTitle').textContent = title;
    $('modalBody').innerHTML = html;
    $('modal').classList.add('show');
}


function closeModal() {
    $('modal').classList.remove('show');
}


// ==================================================
// AI SETTINGS
// ==================================================

async function openSettings() {
    modal(
        'AI Settings',
        '<div class="settings-loading">Loading your settings...</div>'
    );

    try {
        const settings = await api('/api/settings');
        renderSettings(settings);
    } catch (error) {
        $('modalBody').innerHTML = `
            <div class="settings-status error">
                Could not load settings: ${escapeHTML(error.message)}
            </div>
            <button class="settings-button secondary" id="settingsRetryBtn">
                Try Again
            </button>
        `;

        $('settingsRetryBtn').onclick = openSettings;
    }
}


function escapeHTML(value) {
    return String(value ?? '').replace(/[&<>"']/g, char => ({
        '&': '&amp;',
        '<': '&lt;',
        '>': '&gt;',
        '"': '&quot;',
        "'": '&#39;'
    })[char]);
}


function renderSettings(settings) {
    const temperature = Number(settings.temperature ?? 0.7);
    const systemPrompt = settings.system_prompt ||
        'You are a helpful AI assistant.';
    const responseLength = settings.response_length || 'medium';

    $('modalBody').innerHTML = `
        <div class="settings-form">

            <div class="settings-intro">
                Customize how your AI assistant behaves and responds.
            </div>

            <div class="settings-field">
                <div class="settings-label-row">
                    <label for="temperatureInput">Temperature</label>
                    <span class="temperature-value" id="temperatureValue">
                        ${temperature.toFixed(1)}
                    </span>
                </div>

                <input
                    type="range"
                    id="temperatureInput"
                    class="settings-range"
                    min="0"
                    max="2"
                    step="0.1"
                    value="${temperature}"
                >

                <div class="settings-range-labels">
                    <span>0.0 · More focused</span>
                    <span>2.0 · More creative</span>
                </div>

                <p class="settings-help">
                    Lower values make answers more predictable.
                    Higher values make answers more creative.
                </p>
            </div>

            <div class="settings-field">
                <label for="systemPromptInput">System Prompt</label>

                <textarea
                    id="systemPromptInput"
                    class="settings-textarea"
                    rows="6"
                    maxlength="5000"
                    placeholder="Tell your AI assistant how to behave..."
                >${escapeHTML(systemPrompt)}</textarea>

                <div class="settings-range-labels">
                    <span>Instructions for your AI assistant</span>
                    <span id="promptCharacterCount">${systemPrompt.length}/5000</span>
                </div>

                <p class="settings-help">
                    Example: You are a helpful Python tutor.
                    Explain concepts in simple language with examples.
                </p>
            </div>

            <div class="settings-field">
                <label for="responseLengthInput">Response Length</label>

                <select id="responseLengthInput" class="settings-select">
                    <option value="short" ${responseLength === 'short' ? 'selected' : ''}>
                        Short
                    </option>

                    <option value="medium" ${responseLength === 'medium' ? 'selected' : ''}>
                        Medium
                    </option>

                    <option value="long" ${responseLength === 'long' ? 'selected' : ''}>
                        Long
                    </option>
                </select>

                <p class="settings-help">
                    Select how long you want your AI responses to be.
                </p>
            </div>

            <div class="settings-status" id="settingsStatus" aria-live="polite"></div>

            <div class="settings-actions">
                <button
                    type="button"
                    class="settings-button secondary"
                    id="resetSettingsBtn"
                >
                    Reset Defaults
                </button>

                <button
                    type="button"
                    class="settings-button primary"
                    id="saveSettingsBtn"
                >
                    Save Settings
                </button>
            </div>

        </div>
    `;

    $('temperatureInput').addEventListener('input', event => {
        $('temperatureValue').textContent =
            Number(event.target.value).toFixed(1);
    });

    $('systemPromptInput').addEventListener('input', event => {
        $('promptCharacterCount').textContent =
            `${event.target.value.length}/5000`;
    });

    $('saveSettingsBtn').onclick = saveSettings;
    $('resetSettingsBtn').onclick = resetSettings;
}


async function saveSettings() {
    const button = $('saveSettingsBtn');
    const status = $('settingsStatus');

    const temperature = Number($('temperatureInput').value);
    const systemPrompt = $('systemPromptInput').value.trim();
    const responseLength = $('responseLengthInput').value;

    if (!systemPrompt) {
        status.textContent = 'System prompt cannot be empty.';
        status.className = 'settings-status error';
        return;
    }

    if (systemPrompt.length > 5000) {
        status.textContent = 'System prompt cannot exceed 5000 characters.';
        status.className = 'settings-status error';
        return;
    }

    button.disabled = true;
    button.textContent = 'Saving...';

    try {
        const result = await api(
            '/api/settings',
            json('PUT', {
                temperature,
                system_prompt: systemPrompt,
                response_length: responseLength
            })
        );

        status.textContent =
            result.message || 'Settings saved successfully!';

        status.className = 'settings-status success';

        toast('AI settings saved');

    } catch (error) {
        status.textContent = error.message;
        status.className = 'settings-status error';
    } finally {
        button.disabled = false;
        button.textContent = 'Save Settings';
    }
}


async function resetSettings() {
    if (!confirm('Reset all AI settings to their default values?')) {
        return;
    }

    const button = $('resetSettingsBtn');
    const status = $('settingsStatus');

    button.disabled = true;
    button.textContent = 'Resetting...';

    try {
        const result = await api('/api/settings/reset', {
            method: 'POST'
        });

        renderSettings(result);

        const newStatus = $('settingsStatus');
        newStatus.textContent =
            result.message || 'Settings restored to defaults.';

        newStatus.className = 'settings-status success';

        toast('AI settings reset');

    } catch (error) {
        status.textContent = error.message;
        status.className = 'settings-status error';

        button.disabled = false;
        button.textContent = 'Reset Defaults';
    }
}


// ==================================================
// AI MODEL SELECTION
// ==================================================

async function loadModels() {
    const select = $('modelSelect');

    if (!select) {
        console.error('Model selector not found in HTML.');
        return;
    }

    select.disabled = true;
    select.innerHTML = '<option value="">Loading models...</option>';

    try {
        const data = await api('/api/models');

        availableModels = data.available_models || [];
        defaultModel = data.default_model;

        if (!availableModels.length) {
            throw new Error('No AI models available.');
        }

        select.innerHTML = '';

        availableModels.forEach(model => {
            const option = document.createElement('option');
            option.value = model;
            option.textContent = model;
            select.appendChild(option);
        });

        select.value = availableModels.includes(defaultModel)
            ? defaultModel
            : availableModels[0];

        select.disabled = false;

        console.log('Available AI models:', availableModels);
        console.log('Default AI model:', select.value);

    } catch (error) {
        console.error('Could not load AI models:', error);

        select.innerHTML = '<option value="">Models unavailable</option>';
        select.disabled = true;

        toast('Could not load AI models');
    }
}


function getSelectedModel() {
    return $('modelSelect') ? $('modelSelect').value : '';
}


$('modelSelect').addEventListener('change', () => {
    console.log('Selected AI model:', getSelectedModel());
});


// ==================================================
// LOAD CONVERSATIONS
// ==================================================

async function loadConversations(query = '') {
    conversations = query
        ? await api('/api/search?q=' + encodeURIComponent(query))
        : await api('/api/conversations');

    $('chatCount').textContent = conversations.length;
    $('conversationList').innerHTML = '';

    conversations.forEach(c => {
        const button = document.createElement('button');

        button.className =
            'conversation' +
            (c.id === activeId ? ' active' : '');

        const name = document.createElement('span');
        name.className = 'conv-name';
        name.textContent = c.title || 'New Chat';

        button.innerHTML = '<span>◷</span>';
        button.append(name);

        button.onclick = () => openConversation(c.id);

        $('conversationList').append(button);
    });
}


// ==================================================
// ADD MESSAGE
// ==================================================

function addMessage(role, content, id = null) {
    $('welcome').style.display = 'none';

    const row = document.createElement('div');
    row.className = 'message ' +
        (role === 'user' ? 'user' : 'assistant');

    const avatar = document.createElement('div');
    avatar.className = 'avatar';
    avatar.textContent = role === 'user' ? 'Y' : '✦';

    const wrap = document.createElement('div');
    wrap.className = 'message-content';

    const label = document.createElement('div');
    label.className = 'message-role';
    label.textContent = role === 'user' ? 'YOU' : 'VIBE AI';

    const bubble = document.createElement('div');
    bubble.className = 'bubble';
    bubble.textContent = content;

    wrap.append(label, bubble);

    if (role === 'assistant' && id) {
        const tools = document.createElement('div');
        tools.className = 'message-tools';

        const regen = document.createElement('button');
        regen.textContent = '↻ Regenerate';
        regen.onclick = () => regenerate(id);

        tools.append(regen);
        wrap.append(tools);
    }

    if (role === 'user' && id) {
        const tools = document.createElement('div');
        tools.className = 'message-tools';

        const edit = document.createElement('button');
        edit.textContent = '✎ Edit';
        edit.onclick = () => editMessage(id, content);

        tools.append(edit);
        wrap.append(tools);
    }

    row.append(avatar, wrap);
    $('messages').append(row);

    $('chatArea').scrollTop = $('chatArea').scrollHeight;

    return bubble;
}


// ==================================================
// OPEN CONVERSATION
// ==================================================

async function openConversation(id) {
    activeId = id;

    const data = await api(`/api/conversations/${id}`);

    $('messages').innerHTML = '';

    $('welcome').style.display =
        data.messages.length ? 'none' : 'block';

    data.messages.forEach(m => {
        addMessage(m.role, m.content, m.id);
    });

    const c = conversations.find(x => x.id === id);

    $('headerTitle').textContent =
        c?.title || 'Conversation';

    await loadConversations($('searchInput').value.trim());

    if (window.innerWidth < 760) {
        $('sidebar').classList.remove('open');
    }
}


// ==================================================
// CREATE CHAT
// ==================================================

async function createChat() {
    const c = await api(
        '/api/conversations',
        json('POST', { title: 'New Chat' })
    );

    activeId = c.id;

    $('messages').innerHTML = '';
    $('welcome').style.display = 'block';
    $('headerTitle').textContent = 'New conversation';

    await loadConversations();

    $('messageInput').focus();
}


// ==================================================
// SEND MESSAGE USING SELECTED MODEL
// ==================================================

async function sendMessage() {
    const messageText = $('messageInput').value.trim();

    if (!messageText || busy) return;

    const selectedModel = getSelectedModel();

    if (!selectedModel) {
        alert('Please select an AI model first.');
        return;
    }

    if (!activeId) {
        try {
            await createChat();
        } catch (error) {
            alert('Could not create conversation: ' + error.message);
            return;
        }
    }

    $('messageInput').value = '';
    $('messageInput').style.height = 'auto';

    addMessage('user', messageText);

    busy = true;
    $('sendBtn').disabled = true;
    $('modelSelect').disabled = true;

    const bubble = addMessage('assistant', '');

    let responseText = '';

    try {
        const response = await fetch(
            `/chatbot/api/conversations/${activeId}/messages`,
            json('POST', {
                content: messageText,
                model: selectedModel
            })
        );

        if (!response.ok) {
            let errorMessage = 'Could not send message';

            try {
                const errorData = await response.json();
                errorMessage = errorData.detail || errorMessage;
            } catch {}

            throw new Error(errorMessage);
        }

        if (!response.body) {
            throw new Error('Streaming response is unavailable.');
        }

        const reader = response.body.getReader();
        const decoder = new TextDecoder();

        let buffer = '';

        while (true) {
            const { value, done } = await reader.read();

            if (done) break;

            buffer += decoder.decode(value, { stream: true });

            const parts = buffer.split('\n\n');
            buffer = parts.pop();

            for (const part of parts) {
                const line = part
                    .split('\n')
                    .find(x => x.startsWith('data: '));

                if (!line) continue;

                const data = JSON.parse(line.slice(6));

                if (data.token) {
                    responseText += data.token;
                    bubble.textContent = responseText;

                    $('chatArea').scrollTop =
                        $('chatArea').scrollHeight;
                }

                if (data.error) {
                    throw new Error(data.error);
                }
            }
        }

        if (buffer.trim()) {
            const line = buffer
                .split('\n')
                .find(x => x.startsWith('data: '));

            if (line) {
                const data = JSON.parse(line.slice(6));

                if (data.token) {
                    responseText += data.token;
                    bubble.textContent = responseText;
                }

                if (data.error) {
                    throw new Error(data.error);
                }
            }
        }

        await openConversation(activeId);
        await loadConversations();

    } catch (error) {
        bubble.textContent =
            responseText ||
            ('Sorry, something went wrong: ' + error.message);

        console.error('Message error:', error);
        toast('Message failed');

    } finally {
        busy = false;

        $('sendBtn').disabled = false;
        $('modelSelect').disabled = availableModels.length === 0;

        $('messageInput').focus();
    }
}


// ==================================================
// EDIT MESSAGE
// ==================================================

async function editMessage(id, oldText) {
    const value = prompt('Edit your message:', oldText);

    if (
        value === null ||
        !value.trim() ||
        value.trim() === oldText
    ) return;

    if (!confirm(
        'Save edit and regenerate the AI response? Later messages will be removed.'
    )) return;

    try {
        await api(
            `/api/conversations/${activeId}/edit`,
            json('POST', {
                message_id: id,
                content: value.trim()
            })
        );

        await openConversation(activeId);
        toast('Message updated');

    } catch (error) {
        alert(error.message);
    }
}


// ==================================================
// REGENERATE RESPONSE
// ==================================================

async function regenerate(id) {
    if (!confirm(
        'Regenerate this answer? Later messages will be removed.'
    )) return;

    try {
        await api(
            `/api/conversations/${activeId}/regenerate`,
            json('POST', {
                message_id: id
            })
        );

        await openConversation(activeId);
        toast('Response regenerated');

    } catch (error) {
        alert(error.message);
    }
}


// ==================================================
// RENAME CHAT
// ==================================================

async function renameChat() {
    if (!activeId) {
        return alert('Open a conversation first.');
    }

    const current =
        conversations.find(c => c.id === activeId)?.title || '';

    const title = prompt('Enter a new conversation title:', current);

    if (!title?.trim()) return;

    try {
        await api(
            `/api/conversations/${activeId}`,
            json('PATCH', { title: title.trim() })
        );

        await loadConversations();
        $('headerTitle').textContent = title.trim();

    } catch (error) {
        alert(error.message);
    }
}


// ==================================================
// EXPORT SINGLE CHAT AS TXT
// ==================================================

async function exportChat() {
    if (!activeId) {
        return alert('Open a conversation first.');
    }

    try {
        const response = await api(
            `/api/conversations/${activeId}/export`
        );

        const blob = await response.blob();
        const a = document.createElement('a');

        a.href = URL.createObjectURL(blob);
        a.download = `conversation_${activeId}.txt`;

        document.body.appendChild(a);
        a.click();
        a.remove();

        URL.revokeObjectURL(a.href);

    } catch (error) {
        alert(error.message);
    }
}


// ==================================================
// EXPORT COMPLETE JSON BACKUP
// ==================================================

async function exportBackup() {
    const button = $('backupExportBtn');

    if (button) button.disabled = true;

    try {
        const response = await api('/api/backup/export');
        const blob = await response.blob();
        const url = URL.createObjectURL(blob);

        const a = document.createElement('a');
        a.href = url;
        a.download = 'chatbot_backup.json';

        document.body.appendChild(a);
        a.click();
        a.remove();

        URL.revokeObjectURL(url);

        toast('Backup downloaded successfully');
        console.log('JSON backup downloaded successfully.');

    } catch (error) {
        console.error('Backup export error:', error);
        alert('Could not export backup: ' + error.message);

    } finally {
        if (button) button.disabled = false;
    }
}


// ==================================================
// STEP 40: POSTGRESQL DATABASE BACKUP
// ==================================================

async function createDatabaseBackup() {
    const button = $('backupDatabaseBtn');

    if (!button || button.disabled) return;

    const originalHTML = button.innerHTML;

    button.disabled = true;
    button.innerHTML = `
        <span class="backup-icon">◌</span>
        <span class="backup-info">
            <span class="backup-title">Creating backup...</span>
            <span class="backup-description">Please wait</span>
        </span>
    `;

    try {
        const result = await api(
            '/api/backup/database',
            {
                method: 'POST'
            }
        );

        const sizeKB = (
            Number(result.size_bytes || 0) / 1024
        ).toFixed(2);

        toast('Database backup successful');

        alert(
            'PostgreSQL database backup created successfully!\n\n' +
            'Filename: ' + result.filename + '\n' +
            'Size: ' + sizeKB + ' KB\n\n' +
            'Location: exports/'
        );

        console.log('Database backup result:', result);

    } catch (error) {
        console.error('Database backup error:', error);

        alert(
            'Could not create database backup:\n\n' +
            error.message
        );

    } finally {
        button.disabled = false;
        button.innerHTML = originalHTML;
    }
}


// ==================================================
// STEP 43: LIST POSTGRESQL DATABASE BACKUPS
// ==================================================

async function openDatabaseRestore() {
    const button = $('backupDatabaseRestoreBtn');

    if (button) button.disabled = true;

    modal(
        'Restore PostgreSQL Database',
        '<div class="settings-loading">Loading database backups...</div>'
    );

    try {
        const result = await api('/api/backup/database/list');

        renderDatabaseBackups(result);

    } catch (error) {
        $('modalBody').innerHTML = `
            <div class="settings-status error">
                Could not load database backups:
                ${escapeHTML(error.message)}
            </div>

            <button
                type="button"
                class="settings-button secondary"
                id="databaseRestoreRetryBtn"
            >
                Try Again
            </button>
        `;

        $('databaseRestoreRetryBtn').onclick = openDatabaseRestore;

    } finally {
        if (button) button.disabled = false;
    }
}


// ==================================================
// RENDER AVAILABLE DATABASE BACKUPS
// ==================================================

function renderDatabaseBackups(result) {
    const backups = result.backups || [];

    if (!backups.length) {
        $('modalBody').innerHTML = `
            <div class="settings-intro">
                No PostgreSQL backup files were found.
            </div>

            <p class="settings-help">
                Create a database backup first using the
                Database Backup button.
            </p>

            <button
                type="button"
                class="settings-button secondary"
                id="refreshDatabaseBackupsBtn"
            >
                Refresh List
            </button>
        `;

        $('refreshDatabaseBackupsBtn').onclick =
            openDatabaseRestore;

        return;
    }

    const backupOptions = backups.map((backup, index) => {
        const sizeKB = (
            Number(backup.size_bytes || 0) / 1024
        ).toFixed(2);

        return `
            <option value="${index}">
                ${escapeHTML(backup.filename)}
                — ${sizeKB} KB
                — ${escapeHTML(backup.modified_at || 'Unknown date')}
            </option>
        `;
    }).join('');

    $('modalBody').innerHTML = `
        <div class="settings-form">

            <div class="settings-intro">
                Select a PostgreSQL backup file to restore.
            </div>

            <div class="settings-field">
                <label for="databaseBackupSelect">
                    Available database backups
                </label>

                <select
                    id="databaseBackupSelect"
                    class="settings-select"
                >
                    ${backupOptions}
                </select>

                <p class="settings-help">
                    ${backups.length} backup file(s) available.
                </p>
            </div>

            <div class="settings-field">
                <label>Restore destination</label>

                <div class="settings-intro">
                    Chatbot_Restore_Test
                </div>

                <p class="settings-help">
                    Your main Chatbot database will not be selected
                    as the restore destination.
                </p>
            </div>

            <div class="settings-status" id="databaseRestoreStatus"
                aria-live="polite"></div>

            <div class="settings-actions">

                <button
                    type="button"
                    class="settings-button secondary"
                    id="refreshDatabaseBackupsBtn"
                >
                    Refresh List
                </button>

                <button
                    type="button"
                    class="settings-button primary"
                    id="restoreDatabaseBtn"
                >
                    Restore Database
                </button>

            </div>

        </div>
    `;

    $('refreshDatabaseBackupsBtn').onclick =
        openDatabaseRestore;

    $('restoreDatabaseBtn').onclick = () => {
        const selectedIndex = Number(
            $('databaseBackupSelect').value
        );

        const selectedBackup = backups[selectedIndex];

        if (!selectedBackup) {
            alert('Please select a valid backup file.');
            return;
        }

        restoreDatabaseBackup(selectedBackup.filename);
    };
}


// ==================================================
// RESTORE POSTGRESQL DATABASE
// ==================================================

async function restoreDatabaseBackup(filename) {
    if (!filename) {
        alert('Please select a backup file.');
        return;
    }

    const confirmed = confirm(
        'Are you sure you want to restore this PostgreSQL backup?\n\n' +
        'Backup: ' + filename + '\n\n' +
        'Destination: Chatbot_Restore_Test\n\n' +
        'Existing data in Chatbot_Restore_Test may be replaced.\n' +
        'Your main Chatbot database will not be restored over.'
    );

    if (!confirmed) return;

    const button = $('restoreDatabaseBtn');
    const status = $('databaseRestoreStatus');

    button.disabled = true;
    button.textContent = 'Restoring...';

    if (status) {
        status.textContent =
            'Restoring database. Please wait...';

        status.className = 'settings-status';
    }

    try {
        const result = await api(
            '/api/backup/database/restore',
            json('POST', {
                filename,
                confirm_restore: true
            })
        );

        $('modalBody').innerHTML = `
            <div class="settings-status success">
                ${escapeHTML(
                    result.message ||
                    'Database restored successfully!'
                )}
            </div>

            <div class="settings-field">
                <label>Backup file</label>
                <p>${escapeHTML(result.filename || filename)}</p>
            </div>

            <div class="settings-field">
                <label>Restore destination</label>
                <p>${escapeHTML(
                    result.database || 'Chatbot_Restore_Test'
                )}</p>
            </div>

            <button
                type="button"
                class="settings-button primary"
                id="databaseRestoreDoneBtn"
            >
                Done
            </button>
        `;

        $('databaseRestoreDoneBtn').onclick = closeModal;

        toast('Test database restored successfully');

        console.log('PostgreSQL restore result:', result);

    } catch (error) {
        console.error('PostgreSQL restore error:', error);

        if (status) {
            status.textContent =
                'Restore failed: ' + error.message;

            status.className = 'settings-status error';
        } else {
            alert('Database restore failed: ' + error.message);
        }

        button.disabled = false;
        button.textContent = 'Restore Database';
    }
}


// ==================================================
// RESTORE JSON BACKUP
// ==================================================

async function restoreBackup(file) {
    if (!file) return;

    if (!file.name.toLowerCase().endsWith('.json')) {
        alert('Please select a JSON backup file.');
        return;
    }

    if (!confirm(
        'Restore conversations from this backup? Existing conversations will not be deleted.'
    )) return;

    const button = $('backupRestoreBtn');

    if (button) button.disabled = true;

    const form = new FormData();
    form.append('file', file);

    try {
        const result = await api(
            '/api/backup/import',
            {
                method: 'POST',
                body: form
            }
        );

        const restoredConversations =
            result.restored_conversations ??
            result.imported_conversations ??
            result.conversations_count ??
            0;

        const restoredMessages =
            result.restored_messages ??
            result.imported_messages ??
            result.messages_count ??
            0;

        activeId = null;

        $('messages').innerHTML = '';
        $('welcome').style.display = 'block';
        $('headerTitle').textContent = 'New conversation';
        $('searchInput').value = '';

        await loadConversations();

        alert(
            `Backup restored successfully!\n\n` +
            `Conversations restored: ${restoredConversations}\n` +
            `Messages restored: ${restoredMessages}`
        );

        console.log('Backup restore result:', result);

    } catch (error) {
        console.error('Backup restore error:', error);
        alert('Could not restore backup: ' + error.message);

    } finally {
        if (button) button.disabled = false;

        const input = $('backupFileInput');
        if (input) input.value = '';
    }
}


// ==================================================
// BACKUP & RESTORE SIDEBAR UI
// ==================================================

function createBackupControls() {
    if ($('backupControls')) return;

    const clearButton = $('clearBtn');

    if (!clearButton) {
        console.error('Clear All Chats button not found.');
        return;
    }

    const controls = document.createElement('div');

    controls.id = 'backupControls';
    controls.className = 'backup-section';

    controls.innerHTML = `
        <div class="backup-heading">
            BACKUP & RESTORE
        </div>

        <button type="button" id="backupExportBtn"
            class="backup-action backup-export">
            <span class="backup-icon">↓</span>
            <span class="backup-info">
                <span class="backup-title">Export Backup</span>
                <span class="backup-description">
                    Download all conversations
                </span>
            </span>
        </button>

        <button type="button" id="backupRestoreBtn"
            class="backup-action backup-restore">
            <span class="backup-icon">↑</span>
            <span class="backup-info">
                <span class="backup-title">Restore Backup</span>
                <span class="backup-description">
                    Import a JSON backup
                </span>
            </span>
        </button>

        <button type="button" id="backupDatabaseBtn"
            class="backup-action backup-database">
            <span class="backup-icon">▣</span>
            <span class="backup-info">
                <span class="backup-title">Database Backup</span>
                <span class="backup-description">
                    Create PostgreSQL backup
                </span>
            </span>
        </button>

        <button type="button" id="backupDatabaseRestoreBtn"
            class="backup-action backup-restore">
            <span class="backup-icon">↻</span>
            <span class="backup-info">
                <span class="backup-title">Restore Database</span>
                <span class="backup-description">
                    Restore a PostgreSQL backup
                </span>
            </span>
        </button>
    `;

    const fileInput = document.createElement('input');

    fileInput.id = 'backupFileInput';
    fileInput.type = 'file';
    fileInput.accept = '.json,application/json';
    fileInput.style.display = 'none';

    fileInput.onchange = event => {
        restoreBackup(event.target.files[0]);
    };

    controls.appendChild(fileInput);

    clearButton.insertAdjacentElement('afterend', controls);

    $('backupExportBtn').onclick = exportBackup;

    $('backupRestoreBtn').onclick = () => {
        $('backupFileInput').click();
    };

    $('backupDatabaseBtn').onclick = createDatabaseBackup;

    $('backupDatabaseRestoreBtn').onclick =
        openDatabaseRestore;

    console.log('Backup and restore sidebar UI created.');
}


// ==================================================
// TOKEN USAGE
// ==================================================

async function showUsage() {
    if (!activeId) {
        return alert('Open a conversation first.');
    }

    try {
        const u = await api(
            `/api/conversations/${activeId}/usage`
        );

        modal(
            'Token usage',
            `
            <div class="stats-grid">
                <div class="stat-card">
                    <b>${u.prompt_tokens || 0}</b>
                    <span>Prompt tokens</span>
                </div>

                <div class="stat-card">
                    <b>${u.completion_tokens || 0}</b>
                    <span>Completion tokens</span>
                </div>

                <div class="stat-card">
                    <b>${u.total_tokens || 0}</b>
                    <span>Total tokens</span>
                </div>
            </div>

            <p>Usage is shown when the Groq API returns token data.</p>
            `
        );

    } catch (error) {
        alert(error.message);
    }
}


// ==================================================
// STATISTICS
// ==================================================

async function showStats() {
    try {
        const s = await api('/api/statistics');

        modal(
            'Chatbot statistics',
            `
            <div class="stats-grid">
                <div class="stat-card">
                    <b>${s.total_conversations || 0}</b>
                    <span>Conversations</span>
                </div>

                <div class="stat-card">
                    <b>${s.total_messages || 0}</b>
                    <span>Total messages</span>
                </div>

                <div class="stat-card">
                    <b>${s.user_messages || 0}</b>
                    <span>Your messages</span>
                </div>

                <div class="stat-card">
                    <b>${s.ai_responses || 0}</b>
                    <span>AI responses</span>
                </div>
            </div>
            `
        );

    } catch (error) {
        alert(error.message);
    }
}


// ==================================================
// CLEAR ALL CONVERSATIONS
// ==================================================

async function clearAll() {
    if (!confirm(
        'Delete ALL conversations? This cannot be undone.'
    )) return;

    try {
        const result = await api(
            '/api/conversations',
            { method: 'DELETE' }
        );

        activeId = null;

        $('messages').innerHTML = '';
        $('welcome').style.display = 'block';
        $('headerTitle').textContent = 'New conversation';
        $('searchInput').value = '';

        await loadConversations();

        alert(`${result.deleted_count} conversations deleted.`);

    } catch (error) {
        alert(error.message);
    }
}


// ==================================================
// IMPORT SINGLE CONVERSATION AS TXT
// ==================================================

async function importFile(file) {
    if (!file) return;

    const form = new FormData();
    form.append('file', file);

    try {
        const c = await api(
            '/api/import',
            {
                method: 'POST',
                body: form
            }
        );

        await loadConversations();
        await openConversation(c.id);

        alert(`Imported ${c.imported_messages} messages.`);

    } catch (error) {
        alert(error.message);
    }
}


// ==================================================
// EVENT LISTENERS
// ==================================================

$('newChat').onclick = createChat;
$('sendBtn').onclick = sendMessage;
$('renameBtn').onclick = renameChat;
$('exportBtn').onclick = exportChat;
$('usageBtn').onclick = showUsage;
$('statsBtn').onclick = showStats;
$('settingsBtn').onclick = openSettings;
$('clearBtn').onclick = clearAll;
$('modalClose').onclick = closeModal;


$('modal').onclick = event => {
    if (event.target === $('modal')) {
        closeModal();
    }
};


$('menuBtn').onclick = () => {
    $('sidebar').classList.toggle('open');
};


// ==================================================
// ENTER TO SEND
// ==================================================

$('messageInput').addEventListener('keydown', event => {
    if (event.key === 'Enter' && !event.shiftKey) {
        event.preventDefault();
        sendMessage();
    }
});


// ==================================================
// TEXTAREA AUTO HEIGHT
// ==================================================

$('messageInput').addEventListener('input', event => {
    event.target.style.height = 'auto';

    event.target.style.height =
        Math.min(event.target.scrollHeight, 150) + 'px';
});


// ==================================================
// SEARCH CONVERSATIONS
// ==================================================

$('searchInput').addEventListener('input', event => {
    loadConversations(event.target.value.trim())
        .catch(console.error);
});


// ==================================================
// IMPORT TXT FILE EVENT
// ==================================================

$('importFile').onchange = event => {
    importFile(event.target.files[0]);
    event.target.value = '';
};


// ==================================================
// SUGGESTIONS
// ==================================================

document.querySelectorAll('.suggestion').forEach(button => {
    button.onclick = () => {
        $('messageInput').value = button.dataset.prompt;
        sendMessage();
    };
});


// ==================================================
// APPLICATION STARTUP
// ==================================================

async function initializeApp() {
    try {
        createBackupControls();

        await loadModels();
        await loadConversations();

        console.log('Chatbot application started successfully.');

    } catch (error) {
        console.error('Application startup error:', error);
        toast('Could not connect to backend');
    }
}


initializeApp();
