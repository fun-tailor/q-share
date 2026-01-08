// 状态管理
const State = {
    IDLE: 'idle',
    UPLOADING: 'uploading',
    RECEIVING: 'receiving',
    DELETING: 'deleting'
};

let currentState = State.IDLE;
let uploadProgress = 0;
let currentFile = null;
let uploadXHR = null;

// 管理员状态管理
const AdminState = {
    isLoggedIn: false,
    activeTab: 'basic',
    panelOpen: false,
    settings: {},
    unsavedChanges: false
};

// DOM 元素
const centralBar = document.getElementById('central-bar');
const uploadBtn = document.getElementById('upload-btn');
const fileInput = document.getElementById('file-input');
const codeInput = document.getElementById('code-input');
const receiveBtn = document.getElementById('receive-btn');
const errorBanner = document.getElementById('error-banner');
const sidebar = document.getElementById('sidebar');
const squareBtn = document.getElementById('square-btn');
const squarePanel = document.getElementById('square-panel');
const squareSearch = document.getElementById('square-search');
const squareFiles = document.getElementById('square-files');

// 管理员面板 DOM 元素
const adminPanelContainer = document.getElementById('admin-panel-container');
const adminLoginPanel = document.getElementById('admin-login-panel');
const adminMainPanel = document.getElementById('admin-main-panel');
const adminBtn = document.querySelector('.admin-btn');

// 文件类型图标映射
const fileIcons = {
    'pdf': '📕',
    'doc': '📘', 'docx': '📘',
    'xls': '📗', 'xlsx': '📗',
    'ppt': '📓', 'pptx': '📓',
    'txt': '📄',
    'zip': '📦', 'rar': '📦', '7z': '📦',
    'jpg': '🖼️', 'jpeg': '🖼️', 'png': '🖼️', 'gif': '🖼️',
    'mp4': '🎥', 'avi': '🎥', 'mov': '🎥',
    'mp3': '🎵', 'wav': '🎵',
    'js': '📜', 'py': '📜', 'java': '📜', 'cpp': '📜',
    'html': '🌐', 'css': '🎨', 'md': '📝'
};

// 初始化
document.addEventListener('DOMContentLoaded', function() {
    initEventListeners();
    loadSquareFiles();
});

function initEventListeners() {
    // 上传按钮点击
    uploadBtn.addEventListener('click', function() {
        fileInput.click();
    });

    // 文件选择
    fileInput.addEventListener('change', function(e) {
        if (e.target.files.length > 0) {
            handleFileSelect(e.target.files[0]);
        }
    });

    // 文件拖放
    centralBar.addEventListener('dragover', function(e) {
        e.preventDefault();
        if (currentState === State.IDLE) {
            centralBar.style.boxShadow = '0 8px 32px rgba(102, 126, 234, 0.3)';
        }
    });

    centralBar.addEventListener('dragleave', function() {
        centralBar.style.boxShadow = '0 8px 32px rgba(0, 0, 0, 0.15)';
    });

    centralBar.addEventListener('drop', function(e) {
        e.preventDefault();
        centralBar.style.boxShadow = '0 8px 32px rgba(0, 0, 0, 0.15)';
        
        if (e.dataTransfer.files.length > 0 && currentState === State.IDLE) {
            handleFileSelect(e.dataTransfer.files[0]);
        }
    });

    // 接收按钮点击
    receiveBtn.addEventListener('click', function() {
        const code = codeInput.value.trim();
        if (code) {
            // 根据输入框内容决定是接收还是删除
            if (currentState === State.IDLE && code.length >= 16) {
                // 删除码长度通常为16，进入删除流程
                handleDelete(code);
            } else {
                handleReceive(code);
            }
        } else {
            showError('请输入取件码或删除码');
        }
    });

    // 取件码输入框回车
    codeInput.addEventListener('keypress', function(e) {
        if (e.key === 'Enter') {
            const code = codeInput.value.trim();
            if (code) {
                // 根据输入框内容决定是接收还是删除
                if (currentState === State.IDLE && code.length >= 16) {
                    // 删除码长度通常为16，进入删除流程
                    handleDelete(code);
                } else {
                    handleReceive(code);
                }
            }
        }
    });

    // 输入框内容变化时动态更新按钮文本
    codeInput.addEventListener('input', function() {
        const code = codeInput.value.trim();
        if (currentState === State.IDLE) {
            if (code.length >= 16) {
                receiveBtn.textContent = '删除';
                receiveBtn.classList.add('delete-mode');
            } else {
                receiveBtn.textContent = '接收';
                receiveBtn.classList.remove('delete-mode');
            }
        }
    });

    // 取消上传
    document.getElementById('cancel-upload').addEventListener('click', function() {
        if (uploadXHR) {
            uploadXHR.abort();
        }
        resetToIdle();
    });

    // 开始上传
    document.getElementById('start-upload').addEventListener('click', function() {
        if (currentFile) {
            startUpload();
        }
    });

    // 分享次数加减
    document.querySelectorAll('.number-btn').forEach(btn => {
        btn.addEventListener('click', function() {
            const input = document.getElementById('share-count');
            let value = parseInt(input.value);
            
            if (this.classList.contains('plus') && value < 20) {
                input.value = value + 1;
            } else if (this.classList.contains('minus') && value > 1) {
                input.value = value - 1;
            }
        });
    });

    // 文件广场按钮
    squareBtn.addEventListener('click', function() {
        toggleSquarePanel();
    });

    // 文件广场搜索
    squareSearch.addEventListener('input', function() {
        filterSquareFiles(this.value);
    });

    // 上传面板后退按钮
    document.getElementById('back-from-upload').addEventListener('click', function() {
        if (uploadXHR) {
            uploadXHR.abort();
        }
        resetToIdle();
    });

    // 接收面板后退按钮
    document.getElementById('back-from-receive').addEventListener('click', function() {
        resetToIdle();
    });

    // 初始化预览管理器
    PreviewManager.init();
}

// 文件选择处理
function handleFileSelect(file) {
    currentFile = file;
    
    // 更新文件信息显示
    document.getElementById('upload-file-name').textContent = file.name;
    document.getElementById('upload-file-size').textContent = formatFileSize(file.size);
    
    // 生成取件码（在上传前显示）
    const extractCode = generateCode(6);
    document.getElementById('extract-code-display').textContent = extractCode;
    
    // 重置进度
    updateUploadProgress(0);
    
    // 隐藏删除码和备注区域
    document.getElementById('delete-code-section').classList.add('hidden');
    document.getElementById('note-section').classList.add('hidden');
    
    // 重置"更多选项"按钮文本
    const moreBtn = document.querySelector('.more-options-btn');
    if (moreBtn) {
        moreBtn.textContent = '更多选项';
    }
    
    // 重置按钮状态
    const startBtn = document.getElementById('start-upload');
    const cancelBtn = document.getElementById('cancel-upload');
    if (startBtn) {
        startBtn.disabled = false;
        startBtn.textContent = '开始上传';
        startBtn.style.background = '';
        startBtn.style.cursor = '';
    }
    if (cancelBtn) {
        cancelBtn.textContent = '取消';
    }
    
    // 切换到上传配置状态
    switchState(State.UPLOADING);
    
    // 自动复制取件码到剪贴板（延迟一小段时间确保DOM已更新）
    setTimeout(() => {
        const code = document.getElementById('extract-code-display').textContent;
        if (code && code !== '等待上传...') {
            navigator.clipboard.writeText(code)
                .then(() => {
                    // 可以添加视觉反馈，但不干扰用户
                    const display = document.getElementById('extract-code-display');
                    const originalColor = display.style.color;
                    display.style.color = '#10b981';
                    setTimeout(() => {
                        display.style.color = originalColor;
                    }, 1000);
                })
                .catch(err => {
                    console.log('自动复制失败:', err);
                });
        }
    }, 100);
}

// 开始上传
function startUpload() {
    const formData = new FormData();
    formData.append('file', currentFile);
    formData.append('max_downloads', document.getElementById('share-count').value);
    formData.append('expire_hours', document.getElementById('expire-time').value * 24);
    formData.append('note', document.getElementById('note-input').value);
    formData.append('share_to_square', document.getElementById('share-to-square').checked);
    
    // 发送预生成的取件码
    const extractCode = document.getElementById('extract-code-display').textContent;
    if (extractCode && extractCode !== '等待上传...') {
        formData.append('extract_code', extractCode);
    }
    
    // 显示进度
    updateUploadProgress(0);
    
    // 使用真实的上传进度事件
    const xhr = new XMLHttpRequest();
    uploadXHR = xhr;
    
    xhr.open('POST', '/upload', true);
    
    // 进度事件
    xhr.upload.onprogress = (event) => {
        if (event.lengthComputable) {
            const progress = (event.loaded / event.total) * 100;
            updateUploadProgress(progress);
        }
    };
    
    xhr.onload = () => {
        if (xhr.status === 200) {
            try {
                const response = JSON.parse(xhr.responseText);
                
                // 上传成功
                updateUploadProgress(100);
                
                // 服务器返回的取件码应该和我们发送的一致（或者如果没发送则使用服务器生成的）
                // 删除码由服务器生成
                document.getElementById('delete-code-display').textContent = response.delete_code;
                
                // 显示删除码和备注区域
                document.getElementById('delete-code-section').classList.remove('hidden');
                document.getElementById('note-section').classList.remove('hidden');
                
                // 更新按钮状态
                const startBtn = document.getElementById('start-upload');
                const cancelBtn = document.getElementById('cancel-upload');
                
                startBtn.disabled = true;
                startBtn.textContent = '上传完成';
                startBtn.style.background = '#6b7280';
                startBtn.style.cursor = 'not-allowed';
                
                cancelBtn.textContent = '返回';
                
                // 自动复制取件码到剪贴板
                setTimeout(() => {
                    copyExtractCode();
                }, 300);
                
                // 如果勾选了分享到文件广场，自动刷新文件广场
                if (document.getElementById('share-to-square').checked) {
                    setTimeout(() => {
                        loadSquareFiles();
                    }, 500);
                }
                
                // 上传成功后不自动关闭面板，让用户可以看到删除码和取件码
                // 用户需要手动点击返回按钮来关闭面板
            } catch (e) {
                showError('上传响应解析失败');
                setTimeout(resetToIdle, 2000);
            }
        } else {
            // 上传失败，取件码自动失效（因为没有保存到数据库）
            showError('上传失败，取件码已失效');
            setTimeout(resetToIdle, 2000);
        }
    };
    
    xhr.onerror = () => {
        // 网络错误，取件码失效
        showError('网络错误，上传失败，取件码已失效');
        setTimeout(resetToIdle, 2000);
    };
    
    xhr.send(formData);
}

// 更新上传进度
function updateUploadProgress(percentage) {
    uploadProgress = percentage;
    
    // 使用紧凑进度条
    const circle = document.querySelector('.progress-ring-circle');
    if (!circle) return;
    
    const radius = 20;
    const circumference = 2 * Math.PI * radius;
    const offset = circumference - (percentage / 100) * circumference;
    
    circle.style.strokeDashoffset = offset;
    document.querySelector('.progress-text-compact').textContent = Math.round(percentage) + '%';
    
    // 上传完成显示成功标志
    if (percentage >= 100) {
        document.querySelector('.progress-text-compact').style.opacity = '0';
        document.querySelector('.progress-success-compact').style.opacity = '1';
    } else {
        document.querySelector('.progress-text-compact').style.opacity = '1';
        document.querySelector('.progress-success-compact').style.opacity = '0';
    }
}

// 处理接收
function handleReceive(code) {
    // 模拟API请求
    fetch(`/api/receive/${code}`)
        .then(response => response.json())
        .then(data => {
            if (data.success) {
                showReceivePanel(data.file);
            } else {
                showError(data.message || '取件码无效');
            }
        })
        .catch(error => {
            showError('网络错误，请重试');
        });
}

// 处理删除
function handleDelete(code) {
    // 先查询文件信息，确认文件存在
    fetch(`/api/delete-check/${code}`)
        .then(response => {
            if (response.status === 404) {
                throw new Error('删除码无效');
            }
            return response.json();
        })
        .then(data => {
            if (data.success) {
                showDeletePanel(data.file, code);
            } else {
                showError(data.message || '删除码无效');
            }
        })
        .catch(error => {
            showError(error.message || '删除码无效');
        });
}

// 显示删除面板
function showDeletePanel(file, deleteCode) {
    // 创建删除面板HTML
    const deletePanel = document.createElement('div');
    deletePanel.id = 'delete-panel';
    deletePanel.className = 'delete-panel';
    deletePanel.innerHTML = `
        <div class="back-button-row">
            <button id="back-from-delete" class="back-btn" title="返回">
                <svg viewBox="0 0 24 24">
                    <path d="M20 11H7.83l5.59-5.59L12 4l-8 8 8 8 1.41-1.41L7.83 13H20v-2z"/>
                </svg>
            </button>
        </div>
        
        <div class="file-details">
            <div class="file-icon">${getFileIcon(file.name)}</div>
            <div class="file-info">
                <div class="file-name">${file.name}</div>
                <div class="file-size">${formatFileSize(file.size)}</div>
            </div>
        </div>
        
        <div class="delete-actions">
            <button class="cancel-delete-btn">取消</button>
            <button class="confirm-delete-btn">确认删除</button>
        </div>
    `;
    
    // 添加到central-bar
    centralBar.appendChild(deletePanel);
    
    // 绑定事件
    document.getElementById('back-from-delete').addEventListener('click', closeDeletePanel);
    document.querySelector('.cancel-delete-btn').addEventListener('click', closeDeletePanel);
    document.querySelector('.confirm-delete-btn').addEventListener('click', function() {
        confirmDelete(deleteCode);
    });
    
    // 切换到删除状态
    switchState('deleting');
}

// 关闭删除面板
function closeDeletePanel() {
    const deletePanel = document.getElementById('delete-panel');
    if (deletePanel) {
        deletePanel.remove();
    }
    resetToIdle();
}

// 确认删除
function confirmDelete(deleteCode) {
    fetch(`/d/${deleteCode}`)
        .then(response => {
            if (response.ok) {
                // 显示成功消息
                showDeleteSuccess();
            } else {
                return response.json().then(data => {
                    throw new Error(data.detail || '删除失败');
                });
            }
        })
        .catch(error => {
            showError(error.message || '删除失败');
            setTimeout(closeDeletePanel, 2000);
        });
}

// 显示删除成功消息
function showDeleteSuccess() {
    const deletePanel = document.getElementById('delete-panel');
    if (deletePanel) {
        deletePanel.innerHTML = `
            <div class="delete-success">
                <div class="success-icon">✓</div>
                <h3>删除成功</h3>
                <p>文件已永久删除</p>
            </div>
        `;
        
        setTimeout(() => {
            closeDeletePanel();
        }, 2000);
    }
}

// 显示接收面板
function showReceivePanel(file) {
    // 更新文件信息
    document.getElementById('receive-file-name').textContent = file.name;
    document.getElementById('receive-file-size').textContent = formatFileSize(file.size);
    document.getElementById('receive-note').textContent = file.note || '无';
    document.getElementById('remaining-downloads').textContent = file.remaining_downloads;
    document.getElementById('remaining-time').textContent = file.remaining_time;
    
    // 设置文件图标
    const icon = getFileIcon(file.name);
    document.getElementById('receive-file-icon').textContent = icon;
    
    // 设置下载按钮事件
    document.querySelector('.download-btn').onclick = function() {
        downloadFile(file.download_url);
    };
    
    // 设置查看按钮事件
    document.querySelector('.preview-btn').onclick = function() {
        previewFile(file);
    };
    
    // 切换到接收状态
    switchState(State.RECEIVING);
}

// 切换状态
function switchState(state) {
    currentState = state;
    centralBar.className = 'central-bar ' + state;
    
    // 控制central-bar-content的显示/隐藏
    const content = document.querySelector('.central-bar-content');
    if (state === State.IDLE) {
        content.style.display = 'flex';
        // 重置按钮文本
        receiveBtn.textContent = '接收';
        receiveBtn.classList.remove('delete-mode');
    } else {
        content.style.display = 'none';
    }
    
    // 如果是闲置状态，清空输入
    if (state === State.IDLE) {
        codeInput.value = '';
        currentFile = null;
        uploadProgress = 0;
    }
}

// 重置到闲置状态
function resetToIdle() {
    // 清除可能存在的删除面板
    const deletePanel = document.getElementById('delete-panel');
    if (deletePanel) {
        deletePanel.remove();
    }
    
    // 重置上传按钮状态
    const startBtn = document.getElementById('start-upload');
    const cancelBtn = document.getElementById('cancel-upload');
    
    if (startBtn) {
        startBtn.disabled = false;
        startBtn.textContent = '开始上传';
        startBtn.style.background = '';
        startBtn.style.cursor = '';
    }
    
    if (cancelBtn) {
        cancelBtn.textContent = '取消';
    }
    
    switchState(State.IDLE);
}

// 显示错误
function showError(message) {
    errorBanner.textContent = message;
    errorBanner.classList.add('show');
    
    setTimeout(() => {
        errorBanner.classList.remove('show');
    }, 3000);
}

// 生成随机码
function generateCode(length) {
    const chars = 'ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789';
    let result = '';
    for (let i = 0; i < length; i++) {
        result += chars.charAt(Math.floor(Math.random() * chars.length));
    }
    return result;
}

// 格式化文件大小
function formatFileSize(bytes) {
    if (bytes === 0) return '0 Bytes';
    const k = 1024;
    const sizes = ['Bytes', 'KB', 'MB', 'GB', 'TB'];
    const i = Math.floor(Math.log(bytes) / Math.log(k));
    return parseFloat((bytes / Math.pow(k, i)).toFixed(2)) + ' ' + sizes[i];
}

// 获取文件图标
function getFileIcon(filename) {
    const extension = filename.split('.').pop().toLowerCase();
    return fileIcons[extension] || '📄';
}

// 复制提取码
function copyExtractCode() {
    const code = document.getElementById('extract-code-display').textContent;
    const copyBtn = document.querySelector('.copy-btn');
    
    navigator.clipboard.writeText(code)
        .then(() => {
            // 添加复制成功的反馈
            const originalText = copyBtn.textContent;
            copyBtn.textContent = '已复制';
            copyBtn.style.background = '#10b981';
            
            setTimeout(() => {
                copyBtn.textContent = originalText;
                copyBtn.style.background = '';
            }, 2000);
        })
        .catch(err => {
            console.error('复制失败:', err);
            copyBtn.textContent = '复制失败';
            setTimeout(() => {
                copyBtn.textContent = '复制';
            }, 2000);
        });
}

// 复制删除码
function copyDeleteCode() {
    const code = document.getElementById('delete-code-display').textContent;
    const copyBtn = document.querySelector('.copy-btn');
    
    navigator.clipboard.writeText(code)
        .then(() => {
            // 添加复制成功的反馈
            const originalText = copyBtn.textContent;
            copyBtn.textContent = '已复制';
            copyBtn.style.background = '#10b981';
            
            setTimeout(() => {
                copyBtn.textContent = originalText;
                copyBtn.style.background = '';
            }, 2000);
        })
        .catch(err => {
            console.error('复制失败:', err);
            copyBtn.textContent = '复制失败';
            setTimeout(() => {
                copyBtn.textContent = '复制';
            }, 2000);
        });
}

// 切换删除码和备注显示
function toggleDeleteCode() {
    const deleteSection = document.getElementById('delete-code-section');
    const noteSection = document.getElementById('note-section');
    const btn = document.querySelector('.more-options-btn');
    
    const isHidden = deleteSection.classList.contains('hidden');
    
    if (isHidden) {
        deleteSection.classList.remove('hidden');
        noteSection.classList.remove('hidden');
        btn.textContent = '隐藏更多选项';
    } else {
        deleteSection.classList.add('hidden');
        noteSection.classList.add('hidden');
        btn.textContent = '更多选项';
    }
}

// 下载文件
async function downloadFile(url) {
    try {
        // 使用 fetch 获取文件响应
        const response = await fetch(url);
        
        if (!response.ok) {
            throw new Error(`下载失败: ${response.status}`);
        }
        
        // 从 header 获取 Base64 编码的原始文件名
        const encodedFilename = response.headers.get('X-Original-Filename');
        
        let filename = 'download';
        
        if (encodedFilename) {
            try {
                // Base64 解码得到字节数组
                const bytes = Uint8Array.from(atob(encodedFilename), c => c.charCodeAt(0));
                // UTF-8 解码得到原始文件名
                const originalFilename = new TextDecoder('utf-8').decode(bytes);
                filename = originalFilename;
            } catch (e) {
                console.error('文件名解码失败:', e);
                // 如果解码失败，尝试从 Content-Disposition 获取
                const contentDisposition = response.headers.get('Content-Disposition');
                if (contentDisposition) {
                    const match = contentDisposition.match(/filename="(.+)"/);
                    if (match) {
                        filename = match[1];
                    }
                }
            }
        }
        
        // 获取文件内容
        const blob = await response.blob();
        
        // 创建下载链接
        const downloadUrl = window.URL.createObjectURL(blob);
        const a = document.createElement('a');
        a.href = downloadUrl;
        a.download = filename;
        
        // 添加到 DOM 并点击
        document.body.appendChild(a);
        a.click();
        
        // 清理
        document.body.removeChild(a);
        window.URL.revokeObjectURL(downloadUrl);
        
    } catch (error) {
        console.error('下载出错:', error);
        // 降级方案：使用原始方法
        window.open(url, '_blank');
    }
}

// 预览文件
function previewFile(file) {
    if (file.type === 'image') {
        window.open(file.preview_url, '_blank');
    } else if (file.type === 'video') {
        // 视频预览
        const videoPreview = document.createElement('div');
        videoPreview.style.position = 'fixed';
        videoPreview.style.top = '0';
        videoPreview.style.left = '0';
        videoPreview.style.width = '100%';
        videoPreview.style.height = '100%';
        videoPreview.style.backgroundColor = 'rgba(0, 0, 0, 0.9)';
        videoPreview.style.zIndex = '9999';
        videoPreview.style.display = 'flex';
        videoPreview.style.justifyContent = 'center';
        videoPreview.style.alignItems = 'center';

        const video = document.createElement('video');
        video.src = file.preview_url;
        video.controls = true;
        video.style.maxWidth = '90%';
        video.style.maxHeight = '90%';
        video.style.outline = 'none';

        videoPreview.appendChild(video);
        document.body.appendChild(videoPreview);

        // 点击背景关闭预览
        videoPreview.addEventListener('click', function(e) {
            if (e.target === videoPreview) {
                document.body.removeChild(videoPreview);
            }
        });
        
        // 播放视频
        video.play().catch(e => console.log('Autoplay prevented:', e));
    } else if (file.type === 'audio') {
        // 音频预览
        const audioPreview = document.createElement('div');
        audioPreview.style.position = 'fixed';
        audioPreview.style.bottom = '20px';
        audioPreview.style.right = '20px';
        audioPreview.style.backgroundColor = 'rgba(218, 218, 218, 0.4)';
        audioPreview.style.padding = '10px';
        audioPreview.style.borderRadius = '5px';
        audioPreview.style.zIndex = '9999';

        const audio = document.createElement('audio');
        audio.src = file.preview_url;
        audio.controls = true;
        audio.style.outline = 'none';

        const closeBtn = document.createElement('button');
        closeBtn.textContent = '×';
        closeBtn.style.position = 'absolute';
        closeBtn.style.top = '5px';
        closeBtn.style.right = '5px';
        closeBtn.style.background = 'none';
        closeBtn.style.border = 'none';
        closeBtn.style.color = 'white';
        closeBtn.style.fontSize = '16px';
        closeBtn.style.cursor = 'pointer';

        closeBtn.addEventListener('click', function() {
            document.body.removeChild(audioPreview);
        });

        audioPreview.appendChild(audio);
        audioPreview.appendChild(closeBtn);
        document.body.appendChild(audioPreview);

        // 播放音频
        audio.play().catch(e => console.log('Autoplay prevented:', e));
    } else {
        // 对于不支持预览的文件类型，直接下载
        downloadFile(file.download_url);
    }
}

// 转到管理后台 - 现在打开集成面板
function goToAdmin() {
    handleAdminButtonClick();
}

// 切换文件广场面板
function toggleSquarePanel() {
    const squarePanel = document.getElementById('square-panel');
    const squareBtn = document.getElementById('square-btn');
    
    if (squarePanel.classList.contains('active')) {
        // 关闭面板
        squarePanel.classList.add('closing');
        squareBtn.classList.remove('active');
        
        setTimeout(() => {
            squarePanel.classList.remove('active', 'closing');
        }, 200);
    } else {
        // 关闭管理员面板（互斥）
        if (adminPanelContainer && adminPanelContainer.classList.contains('active')) {
            closeAdminPanel();
        }
        
        // 打开面板
        squarePanel.classList.add('active');
        squareBtn.classList.add('active');
        
        // 加载文件列表
        loadSquareFiles();
    }
}

function openSquarePanel() {
    squarePanel.classList.add('active');
    squareBtn.classList.add('active');
    // 每次打开文件广场时自动刷新文件列表
    loadSquareFiles();
}

function closeSquarePanel() {
    const squarePanel = document.getElementById('square-panel');
    const squareBtn = document.getElementById('square-btn');
    
    squarePanel.classList.add('closing');
    squareBtn.classList.remove('active');
    
    setTimeout(() => {
        squarePanel.classList.remove('active', 'closing');
    }, 200);
}

// 添加管理员按钮激活状态处理
document.querySelector('.admin-btn').addEventListener('click', function() {
    handleAdminButtonClick();
});



// 阻止面板内部点击事件冒泡
squarePanel.addEventListener('click', function(e) {
    e.stopPropagation();
});



// 加载文件广场文件
function loadSquareFiles() {
    // 调用API获取真实的文件列表
    fetch('/api/files/public')
        .then(response => response.json())
        .then(files => {
            renderSquareFiles(files);
        })
        .catch(error => {
            console.error('加载文件广场失败:', error);
            // 如果API调用失败，显示空状态
            squareFiles.innerHTML = `
                <div class="empty-state">
                    <div class="empty-icon">📂</div>
                    <p class="empty-text">暂无公开文件</p>
                </div>
            `;
        });
}

// 渲染文件广场文件
function renderSquareFiles(files) {
    squareFiles.innerHTML = '';
    
    if (files.length === 0) {
        squareFiles.innerHTML = `
            <div class="empty-state">
                <div class="empty-icon">📂</div>
                <p class="empty-text">暂无公开文件</p>
            </div>
        `;
        return;
    }
    
    files.forEach(file => {
        const fileItem = document.createElement('div');
        fileItem.className = 'file-item';
        fileItem.onclick = () => handleSquareFileClick(file);
        
        const icon = getFileIcon(file.name);
        const size = formatFileSize(file.size);
        const timeAgo = formatTimeAgo(file.uploaded_at);
        
        fileItem.innerHTML = `
            <div class="file-item-icon"><span>${icon}</span></div>
            <div class="file-item-info">
                <div class="file-item-name">${file.name}</div>
                <div class="file-item-meta">${size} · ${timeAgo}</div>
            </div>
        `;
        
        squareFiles.appendChild(fileItem);
    });
}

// 过滤文件广场文件
function filterSquareFiles(searchTerm) {
    // 这里应该调用API进行搜索
    // 现在只是简单模拟
    const items = document.querySelectorAll('.file-item');
    items.forEach(item => {
        const fileName = item.querySelector('.file-item-name').textContent.toLowerCase();
        if (fileName.includes(searchTerm.toLowerCase())) {
            item.style.display = 'flex';
        } else {
            item.style.display = 'none';
        }
    });
}

// 处理文件广场文件点击
function handleSquareFileClick(file) {
    // 使用文件广场API返回的数据构造文件对象
    // API返回: {id, name, size, uploaded_at, type, extract_code, expires_at, max_downloads}
    const mockFile = {
        name: file.name,
        size: file.size,
        note: '来自文件广场',
        remaining_downloads: '无限制',  // 文件广场显示无限次数
        remaining_time: calculateRemainingTime(file.expires_at),  // 计算剩余时间
        download_url: `/d/${file.extract_code}`,  // 使用提取码构造下载URL
        preview_url: `/api/preview/${file.id}`,    // 预览URL使用文件ID
        type: file.type
    };
    
    showReceivePanel(mockFile);
}

// 计算剩余时间
function calculateRemainingTime(expiresAt) {
    const now = new Date();
    const expires = new Date(expiresAt);
    const diffMs = expires - now;
    
    if (diffMs <= 0) {
        return '已过期';
    }
    
    const diffHours = Math.floor(diffMs / 3600000);
    
    if (diffHours < 24) {
        return `${diffHours}小时`;
    } else {
        const diffDays = Math.floor(diffHours / 24);
        return `${diffDays}天`;
    }
}

// 格式化时间显示
function formatTimeAgo(dateString) {
    const date = new Date(dateString);
    const now = new Date();
    const diffMs = now - date;
    const diffMins = Math.floor(diffMs / 60000);
    const diffHours = Math.floor(diffMs / 3600000);
    const diffDays = Math.floor(diffMs / 86400000);
    
    if (diffMins < 60) {
        return `${diffMins}分钟前`;
    } else if (diffHours < 24) {
        return `${diffHours}小时前`;
    } else {
        return `${diffDays}天前`;
    }
}

// 26-1 预览 widget
// 预览组件管理
const PreviewManager = {
    currentPreview: null,
    
    init() {
        // 创建预览容器
        this.createPreviewContainer();
        
        // ESC键关闭预览
        document.addEventListener('keydown', (e) => {
            if (e.key === 'Escape' && this.currentPreview) {
                this.closePreview();
            }
        });
    },
    
    createPreviewContainer() {
        const overlay = document.createElement('div');
        overlay.className = 'preview-overlay';
        overlay.id = 'preview-overlay';
        overlay.onclick = (e) => {
            if (e.target === overlay) {
                this.closePreview();
            }
        };
        
        const container = document.createElement('div');
        container.className = 'preview-container';
        overlay.appendChild(container);
        
        document.body.appendChild(overlay);
    },
    
    previewFile(file) {
        const type = this.getFileType(file.name);
        
        switch (type) {
            case 'image':
                this.showImagePreview(file);
                break;
            case 'video':
                this.showVideoPreview(file);
                break;
            case 'audio':
                this.showAudioPreview(file);
                break;
            default:
                this.showDocumentPreview(file);
                break;
        }
    },
    
    getFileType(filename) {
        const extension = filename.split('.').pop().toLowerCase();
        const imageTypes = ['jpg', 'jpeg', 'png', 'gif', 'bmp', 'webp', 'svg'];
        const videoTypes = ['mp4', 'avi', 'mov', 'wmv', 'flv', 'webm', 'mkv'];
        const audioTypes = ['mp3', 'wav', 'ogg', 'flac', 'aac', 'm4a'];
        
        if (imageTypes.includes(extension)) return 'image';
        if (videoTypes.includes(extension)) return 'video';
        if (audioTypes.includes(extension)) return 'audio';
        return 'document';
    },
    
    showImagePreview(file) {
        const overlay = document.getElementById('preview-overlay');
        const container = overlay.querySelector('.preview-container');
        
        container.innerHTML = `
            <div class="preview-header">
                <div class="preview-title">
                    图片预览: <span class="preview-file-name">${file.name}</span>
                </div>
                <button class="close-preview" onclick="PreviewManager.closePreview()">
                    <svg viewBox="0 0 24 24">
                        <path d="M19 6.41L17.59 5 12 10.59 6.41 5 5 6.41 10.59 12 5 17.59 6.41 19 12 13.41 17.59 19 19 17.59 13.41 12z"/>
                    </svg>
                </button>
            </div>
            <div class="preview-content">
                <div class="image-preview">
                    <img src="${file.preview_url}" alt="${file.name}" 
                         onerror="this.src='data:image/svg+xml;base64,PHN2ZyB3aWR0aD0iNDAwIiBoZWlnaHQ9IjMwMCIgdmlld0JveD0iMCAwIDQwMCAzMDAiIGZpbGw9Im5vbmUiIHhtbG5zPSJodHRwOi8vd3d3LnczLm9yZy8yMDAwL3N2ZyI+PHJlY3Qgd2lkdGg9IjQwMCIgaGVpZ2h0PSIzMDAiIGZpbGw9IiNFRkVGRUYiIHJ4PSIxMiIvPjxwYXRoIGQ9Ik0xNjAgMTIwSDEyMHY0MGg0MHYtNDBaIiBmaWxsPSIjQ0NDIi8+PHJlY3QgeD0iMTYwIiB5PSIxMjAiIHdpZHRoPSIxMjAiIGhlaWdodD0iODAiIHJ4PSI4IiBmaWxsPSIjRUVFRUVFIi8+PHBhdGggZD0iTTIwMCAyMDBsLTQwLTQwIDIwLTIwIDIwIDIwIDQwLTQwdjQwaC00MFoiIGZpbGw9IiNDQ0MiLz48L3N2Zz4='">
                </div>
            </div>
        `;
        
        this.openPreview();
    },
    
    showVideoPreview(file) {
        const overlay = document.getElementById('preview-overlay');
        const container = overlay.querySelector('.preview-container');
        
        container.innerHTML = `
            <div class="preview-header">
                <div class="preview-title">
                    视频预览: <span class="preview-file-name">${file.name}</span>
                </div>
                <button class="close-preview" onclick="PreviewManager.closePreview()">
                    <svg viewBox="0 0 24 24">
                        <path d="M19 6.41L17.59 5 12 10.59 6.41 5 5 6.41 10.59 12 5 17.59 6.41 19 12 13.41 17.59 19 19 17.59 13.41 12z"/>
                    </svg>
                </button>
            </div>
            <div class="preview-content">
                <div class="video-preview">
                    <video id="preview-video" src="${file.preview_url}" preload="metadata" onclick="PreviewManager.toggleVideoPlay()"></video>
                    <div class="video-controls">
                        <button class="play-btn" id="play-btn">
                            <svg viewBox="0 0 24 24">
                                <path d="M8 5v14l11-7z"/>
                            </svg>
                        </button>
                        <div class="progress-container" id="progress-container">
                            <div class="progress-bar" id="progress-bar"></div>
                        </div>
                        <div class="time-display" id="time-display">00:00 / 00:00</div>
                        <div class="volume-control">
                            <div class="volume-slider" id="volume-slider">
                                <div class="volume-level" id="volume-level" style="width: 100%"></div>
                            </div>
                        </div>
                        <button class="fullscreen-btn" id="fullscreen-btn">
                            <svg viewBox="0 0 24 24">
                                <path d="M7 14H5v5h5v-2H7v-3zm-2-4h2V7h3V5H5v5zm12 7h-3v2h5v-5h-2v3zM14 5v2h3v3h2V5h-5z"/>
                            </svg>
                        </button>
                    </div>
                </div>
            </div>
        `;
        
        this.openPreview();
        
        // 初始化视频控制
        setTimeout(() => this.initVideoControls(), 100);
    },
    
    initVideoControls() {
        const video = document.getElementById('preview-video');
        const playBtn = document.getElementById('play-btn');
        const progressContainer = document.getElementById('progress-container');
        const progressBar = document.getElementById('progress-bar');
        const timeDisplay = document.getElementById('time-display');
        const volumeSlider = document.getElementById('volume-slider');
        const volumeLevel = document.getElementById('volume-level');
        const fullscreenBtn = document.getElementById('fullscreen-btn');
        
        // 播放/暂停控制
        const togglePlay = () => {
            if (video.paused) {
                video.play();
                playBtn.innerHTML = `
                    <svg viewBox="0 0 24 24">
                        <path d="M6 19h4V5H6v14zm8-14v14h4V5h-4z"/>
                    </svg>
                `;
            } else {
                video.pause();
                playBtn.innerHTML = `
                    <svg viewBox="0 0 24 24">
                        <path d="M8 5v14l11-7z"/>
                    </svg>
                `;
            }
        };
        
        playBtn.onclick = togglePlay;
        
        // 进度控制
        video.addEventListener('timeupdate', () => {
            const progress = (video.currentTime / video.duration) * 100;
            progressBar.style.width = `${progress}%`;
            
            const currentTime = this.formatTime(video.currentTime);
            const duration = this.formatTime(video.duration);
            timeDisplay.textContent = `${currentTime} / ${duration}`;
        });
        
        progressContainer.onclick = (e) => {
            const rect = progressContainer.getBoundingClientRect();
            const pos = (e.clientX - rect.left) / rect.width;
            video.currentTime = pos * video.duration;
        };
        
        // 音量控制
        volumeSlider.onclick = (e) => {
            const rect = volumeSlider.getBoundingClientRect();
            const volume = (e.clientX - rect.left) / rect.width;
            video.volume = Math.max(0, Math.min(1, volume));
            volumeLevel.style.width = `${video.volume * 100}%`;
        };
        
        video.volume = 1;
        
        // 全屏控制
        fullscreenBtn.onclick = () => {
            if (!document.fullscreenElement) {
                video.requestFullscreen().catch(err => {
                    console.log(`全屏请求失败: ${err.message}`);
                });
            } else {
                document.exitFullscreen();
            }
        };
        
        // 视频结束重置
        video.addEventListener('ended', () => {
            playBtn.innerHTML = `
                <svg viewBox="0 0 24 24">
                    <path d="M8 5v14l11-7z"/>
                </svg>
            `;
        });
        
        // 空格键控制播放/暂停
        const spaceKeyHandler = (e) => {
            if (e.code === 'Space') {
                e.preventDefault();
                togglePlay();
            }
        };
        
        // 添加键盘事件监听
        document.addEventListener('keydown', spaceKeyHandler);
        
        // 存储清理函数
        this.videoSpaceKeyHandler = spaceKeyHandler;
        this.toggleVideoPlayFunc = togglePlay;
    },
    
    showAudioPreview(file) {
        const overlay = document.getElementById('preview-overlay');
        const container = overlay.querySelector('.preview-container');
        
        container.innerHTML = `
            <div class="preview-header">
                <div class="preview-title">
                    音频预览: <span class="preview-file-name">${file.name}</span>
                </div>
                <button class="close-preview" onclick="PreviewManager.closePreview()">
                    <svg viewBox="0 0 24 24">
                        <path d="M19 6.41L17.59 5 12 10.59 6.41 5 5 6.41 10.59 12 5 17.59 6.41 19 12 13.41 17.59 19 19 17.59 13.41 12z"/>
                    </svg>
                </button>
            </div>
            <div class="preview-content">
                <div class="audio-preview">
                    <div class="audio-visualizer">
                        <div class="audio-wave">
                            <span class="audio-wave-bar"></span>
                            <span class="audio-wave-bar"></span>
                            <span class="audio-wave-bar"></span>
                            <span class="audio-wave-bar"></span>
                            <span class="audio-wave-bar"></span>
                        </div>
                    </div>
                    <div class="audio-controls">
                        <button class="audio-play-btn" id="audio-play-btn">
                            <svg viewBox="0 0 24 24">
                                <path d="M8 5v14l11-7z"/>
                            </svg>
                        </button>
                        <div class="audio-info">
                            <div class="audio-title">${file.name}</div>
                            <div class="audio-progress">
                                <div class="audio-progress-bar" id="audio-progress-bar">
                                    <div class="audio-progress-fill" id="audio-progress-fill"></div>
                                </div>
                                <div class="audio-time" id="audio-time">00:00</div>
                                <div class="volume-control">
                                    <div class="volume-slider" id="audio-volume-slider">
                                        <div class="volume-level" id="audio-volume-level" style="width: 100%"></div>
                                    </div>
                                </div>
                            </div>
                        </div>
                    </div>
                </div>
            </div>
        `;
        
        this.openPreview();
        
        // 初始化音频控制
        setTimeout(() => this.initAudioControls(file), 100);
    },
    
    initAudioControls(file) {
        const audio = new Audio(file.preview_url);
        const playBtn = document.getElementById('audio-play-btn');
        const progressBar = document.getElementById('audio-progress-bar');
        const progressFill = document.getElementById('audio-progress-fill');
        const timeDisplay = document.getElementById('audio-time');
        const waveBars = document.querySelectorAll('.audio-wave-bar');
        const volumeSlider = document.getElementById('audio-volume-slider');
        const volumeLevel = document.getElementById('audio-volume-level');
        
        // 播放/暂停控制
        const togglePlay = () => {
            if (audio.paused) {
                audio.play();
                playBtn.innerHTML = `
                    <svg viewBox="0 0 24 24">
                        <path d="M6 19h4V5H6v14zm8-14v14h4V5h-4z"/>
                    </svg>
                `;
                
                // 启动波形动画
                waveBars.forEach(bar => {
                    bar.style.animationPlayState = 'running';
                });
            } else {
                audio.pause();
                playBtn.innerHTML = `
                    <svg viewBox="0 0 24 24">
                        <path d="M8 5v14l11-7z"/>
                    </svg>
                `;
                
                // 暂停波形动画
                waveBars.forEach(bar => {
                    bar.style.animationPlayState = 'paused';
                });
            }
        };
        
        playBtn.onclick = togglePlay;
        
        // 进度控制
        audio.addEventListener('timeupdate', () => {
            const progress = (audio.currentTime / audio.duration) * 100;
            progressFill.style.width = `${progress}%`;
            timeDisplay.textContent = this.formatTime(audio.currentTime);
        });
        
        progressBar.onclick = (e) => {
            const rect = progressBar.getBoundingClientRect();
            const pos = (e.clientX - rect.left) / rect.width;
            audio.currentTime = pos * audio.duration;
        };
        
        // 音量控制
        volumeSlider.onclick = (e) => {
            const rect = volumeSlider.getBoundingClientRect();
            const volume = (e.clientX - rect.left) / rect.width;
            audio.volume = Math.max(0, Math.min(1, volume));
            volumeLevel.style.width = `${audio.volume * 100}%`;
        };
        
        // 设置初始音量
        audio.volume = 1;
        
        // 音频结束重置
        audio.addEventListener('ended', () => {
            playBtn.innerHTML = `
                <svg viewBox="0 0 24 24">
                    <path d="M8 5v14l11-7z"/>
                </svg>
            `;
            
            // 停止波形动画
            waveBars.forEach(bar => {
                bar.style.animationPlayState = 'paused';
            });
        });
        
        // 空格键控制播放/暂停
        const spaceKeyHandler = (e) => {
            if (e.code === 'Space') {
                e.preventDefault();
                togglePlay();
            }
        };
        
        // 添加键盘事件监听
        document.addEventListener('keydown', spaceKeyHandler);
        
        // 存储清理函数
        this.currentAudio = audio;
        this.audioSpaceKeyHandler = spaceKeyHandler;
    },
    
    showDocumentPreview(file) {
        const overlay = document.getElementById('preview-overlay');
        const container = overlay.querySelector('.preview-container');
        
        const extension = file.name.split('.').pop().toUpperCase();
        const icon = getFileIcon(file.name);
        
        container.innerHTML = `
            <div class="preview-header">
                <div class="preview-title">
                    文档预览: <span class="preview-file-name">${file.name}</span>
                </div>
                <button class="close-preview" onclick="PreviewManager.closePreview()">
                    <svg viewBox="0 0 24 24">
                        <path d="M19 6.41L17.59 5 12 10.59 6.41 5 5 6.41 10.59 12 5 17.59 6.41 19 12 13.41 17.59 19 19 17.59 13.41 12z"/>
                    </svg>
                </button>
            </div>
            <div class="preview-content">
                <div class="document-preview">
                    <div class="document-icon">${icon}</div>
                    <div class="document-info">
                        <div class="document-name">${file.name}</div>
                        <div class="document-type">${extension} 文件 · ${formatFileSize(file.size)}</div>
                        <div class="document-actions">
                            <button class="document-download-btn" onclick="downloadFile('${file.download_url}')">
                                下载文件
                            </button>
                            <button class="document-download-btn" onclick="PreviewManager.closePreview()" 
                                    style="background: #718096;">
                                取消
                            </button>
                        </div>
                    </div>
                </div>
            </div>
        `;
        
        this.openPreview();
    },
    
    toggleVideoPlay() {
        if (this.toggleVideoPlayFunc) {
            this.toggleVideoPlayFunc();
        }
    },
    
    formatTime(seconds) {
        const mins = Math.floor(seconds / 60);
        const secs = Math.floor(seconds % 60);
        return `${mins.toString().padStart(2, '0')}:${secs.toString().padStart(2, '0')}`;
    },
    
    openPreview() {
        const overlay = document.getElementById('preview-overlay');
        overlay.classList.add('show');
        this.currentPreview = true;
        
        // 阻止背景滚动
        document.body.style.overflow = 'hidden';

        // 添加 ESC 键监听
        this.escKeyHandler = (e) => {
            if (e.key === 'Escape') {
                this.closePreview();
        }
    };
    document.addEventListener('keydown', this.escKeyHandler);


    },
    
    closePreview() {
        const overlay = document.getElementById('preview-overlay');
        overlay.classList.remove('show');
        this.currentPreview = false;
        
        // 恢复背景滚动
        document.body.style.overflow = '';
        
        // 清理音频实例
        if (this.currentAudio) {
            this.currentAudio.pause();
            this.currentAudio = null;
        }
        // 移除 ESC 键监听
        if (this.escKeyHandler) {
            document.removeEventListener('keydown', this.escKeyHandler);
            this.escKeyHandler = null;
        }
        // 移除空格键监听
        if (this.audioSpaceKeyHandler) {
            document.removeEventListener('keydown', this.audioSpaceKeyHandler);
            this.audioSpaceKeyHandler = null;
        }
        // 移除视频空格键监听
        if (this.videoSpaceKeyHandler) {
            document.removeEventListener('keydown', this.videoSpaceKeyHandler);
            this.videoSpaceKeyHandler = null;
        }
        
        // 清除内容
        // const container = overlay.querySelector('.preview-container');
        // container.innerHTML = '';
        // 延迟清除内容，确保过渡动画完成
        setTimeout(() => {
            const container = overlay.querySelector('.preview-container');
            container.innerHTML = '';
        }, 300);
    }
};

// 初始化预览管理器
// PreviewManager.init();

// 更新原有的预览文件函数
function previewFile(file) {
    PreviewManager.previewFile(file);
}

// ==================== 管理员面板功能 ====================

// 处理管理员按钮点击
function handleAdminButtonClick() {
    // 检查管理员面板是否已经打开
    if (adminPanelContainer.classList.contains('active')) {
        // 如果已经打开，关闭它
        closeAdminPanel();
        return;
    }
    
    // 关闭文件广场面板（互斥）
    const squarePanel = document.getElementById('square-panel');
    const squareBtn = document.getElementById('square-btn');
    
    if (squarePanel.classList.contains('active')) {
        squarePanel.classList.add('closing');
        squareBtn.classList.remove('active');
        
        setTimeout(() => {
            squarePanel.classList.remove('active', 'closing');
        }, 200);
    }
    
    // 激活管理员按钮
    adminBtn.classList.add('active');
    
    // 检查登录状态并显示面板
    checkAdminLoginStatus();
}

// 检查管理员登录状态
function checkAdminLoginStatus() {
    // 从cookie中获取管理员token
    const token = getCookie('admin_token');
    
    if (token) {
        // 已登录，显示管理主面板
        AdminState.isLoggedIn = true;
        showAdminMainPanel();
    } else {
        // 未登录，显示登录面板
        AdminState.isLoggedIn = false;
        showAdminLoginPanel();
    }
}

// 辅助函数：从cookie中获取指定名称的值
function getCookie(name) {
    const value = `; ${document.cookie}`;
    const parts = value.split(`; ${name}=`);
    if (parts.length === 2) {
        return parts.pop().split(';').shift();
    }
    return null;
}

// 显示管理员登录面板
function showAdminLoginPanel() {
    // 确保面板容器显示
    if (!adminPanelContainer.classList.contains('active')) {
        adminPanelContainer.style.display = 'flex';
        setTimeout(() => {
            adminPanelContainer.classList.add('active');
        }, 10);
    }
    
    adminLoginPanel.style.display = 'flex';
    adminMainPanel.style.display = 'none';
    
    // 清空密码输入和错误信息
    document.getElementById('admin-password-input').value = '';
    hideLoginError();
}

// 显示管理主面板
function showAdminMainPanel() {
    adminPanelContainer.style.display = 'flex';
    // 延迟添加active类以触发动画
    setTimeout(() => {
        adminPanelContainer.classList.add('active');
    }, 10);
    
    adminLoginPanel.style.display = 'none';
    adminMainPanel.style.display = 'flex';
    
    // 加载配置和统计信息
    loadAdminConfig();
    loadStats();
}

// 关闭管理员面板
function closeAdminPanel() {
    adminPanelContainer.classList.add('closing');
    adminBtn.classList.remove('active');
    
    setTimeout(() => {
        adminPanelContainer.classList.remove('active', 'closing');
        adminPanelContainer.style.display = 'none';
    }, 200);
    
    // 重置状态
    AdminState.panelOpen = false;
    AdminState.unsavedChanges = false;
}

// 管理员登录
function adminLogin() {
    const password = document.getElementById('admin-password-input').value;
    
    if (!password) {
        showLoginError('请输入密码');
        return;
    }
    
    fetch('/admin/login', {
        method: 'POST',
        headers: {
            'Content-Type': 'application/json'
        },
        body: JSON.stringify({ password: password })
    })
    .then(response => {
        if (response.status === 200) {
            // 登录成功 - 检查cookie是否设置成功
            AdminState.isLoggedIn = true;
            
            // 延迟一小段时间确保cookie已设置
            setTimeout(() => {
                const token = getCookie('admin_token');
                if (token) {
                    showAdminMainPanel();
                } else {
                    showLoginError('登录成功但cookie设置失败，请重试');
                }
            }, 100);
        } else {
            // 登录失败
            return response.json().then(data => {
                throw new Error(data.detail || '密码错误');
            });
        }
    })
    .catch(error => {
        showLoginError('登录失败: ' + error.message);
    });
}

// 管理员登出
function adminLogout() {
    fetch('/admin/logout', {
        method: 'POST'
    })
    .then(response => response.json())
    .then(data => {
        // 无论成功与否，都清除登录状态
        AdminState.isLoggedIn = false;
        // 清除 cookie
        document.cookie = 'admin_token=; path=/; expires=Thu, 01 Jan 1970 00:00:00 GMT';
        // 显示登录面板，但不关闭管理 panel
        showAdminLoginPanel();
    })
    .catch(error => {
        console.error('登出失败:', error);
        AdminState.isLoggedIn = false;
        // 清除 cookie - 使用更可靠的方法
        document.cookie = 'admin_token=; path=/; expires=Thu, 01 Jan 1970 00:00:00 GMT; samesite=lax';
        // 显示登录面板，但不关闭管理 panel
        showAdminLoginPanel();
    });
}

// 显示登录错误
function showLoginError(message) {
    const errorDiv = document.getElementById('login-error');
    errorDiv.textContent = message;
    errorDiv.style.display = 'block';
}

// 隐藏登录错误
function hideLoginError() {
    const errorDiv = document.getElementById('login-error');
    errorDiv.style.display = 'none';
}

// 切换管理员选项卡
function switchAdminTab(tabName) {
    // 更新选项卡激活状态
    document.querySelectorAll('.admin-tab').forEach(tab => {
        tab.classList.remove('active');
    });
    document.querySelector(`[data-tab="${tabName}"]`).classList.add('active');
    
    // 更新内容显示
    document.querySelectorAll('.admin-tab-content').forEach(content => {
        content.classList.remove('active');
    });
    document.getElementById(`tab-${tabName}`).classList.add('active');
    
    AdminState.activeTab = tabName;
}

// 加载管理员配置
function loadAdminConfig() {
    fetch('/admin/config')
    .then(response => response.json())
    .then(data => {
        AdminState.settings = data;
        
        // 填充表单
        Object.keys(data).forEach(key => {
            const element = document.getElementById(key);
            if (element) {
                element.value = data[key];
            }
        });
        
        // 更新LOGO预览
        updateLogoPreview();
    })
    .catch(error => {
        showMessage('加载配置失败: ' + error.message, 'error');
    });
}

// 更新LOGO预览
function updateLogoPreview() {
    const logoUrl = document.getElementById('logo_url').value;
    const preview = document.getElementById('logo-preview');
    if (logoUrl) {
        preview.src = logoUrl;
        preview.style.display = 'block';
    } else {
        preview.style.display = 'none';
    }
}

// 保存设置
function saveSettings() {
    const settings = {};
    const fields = [
        'site_title', 'site_subtitle', 'logo_url', 'header_text', 'footer_text',
        'max_upload_size', 'allowed_extensions', 'upload_folder',
        'max_downloads', 'max_expire_hours', 'admin_password'
    ];
    
    fields.forEach(field => {
        const element = document.getElementById(field);
        if (element) {
            settings[field] = element.value;
        }
    });
    
    // 如果密码为空，使用原密码
    if (!settings.admin_password) {
        settings.admin_password = AdminState.settings.admin_password;
    }
    
    fetch('/admin/config', {
        method: 'POST',
        headers: {
            'Content-Type': 'application/json'
        },
        body: JSON.stringify(settings)
    })
    .then(response => response.json())
    .then(data => {
        if (data.success) {
            showMessage('设置保存成功！', 'success');
            loadAdminConfig(); // 重新加载配置
        } else {
            showMessage('设置保存失败: ' + data.error, 'error');
        }
    })
    .catch(error => {
        showMessage('设置保存失败: ' + error.message, 'error');
    });
}

// 加载统计信息
function loadStats() {
    fetch('/admin/stats')
    .then(response => response.json())
    .then(data => {
        document.getElementById('total-files').textContent = data.total_files;
        document.getElementById('active-files').textContent = data.active_files;
        document.getElementById('expired-files').textContent = data.expired_files;
        document.getElementById('limit-reached-files').textContent = data.limit_reached_files;
        document.getElementById('total-size').textContent = data.total_size;
        document.getElementById('upload-folder-display').textContent = data.upload_folder;
    })
    .catch(error => {
        console.error('获取统计信息失败:', error);
    });
}

// 清理系统
function cleanupSystem() {
    if (!confirm('确定要清理系统缓存吗？这将删除孤立的文件和临时数据。')) {
        return;
    }
    
    fetch('/admin/cleanup', {
        method: 'POST'
    })
    .then(response => response.json())
    .then(data => {
        if (data.success) {
            showMessage(`系统清理完成！清理了 ${data.cleanup_count} 个文件。`, 'success');
            loadStats(); // 重新加载统计信息
        } else {
            showMessage('系统清理失败: ' + data.error, 'error');
        }
    })
    .catch(error => {
        showMessage('系统清理失败: ' + error.message, 'error');
    });
}

// 重置系统
function resetSystem() {
    const password = document.getElementById('reset-confirm-password').value;
    
    if (!password) {
        showMessage('请输入管理员密码', 'error');
        return;
    }
    
    if (!confirm('⚠️ 警告：此操作将删除所有文件和记录，恢复到初始状态！\n\n确定要继续吗？')) {
        return;
    }
    
    if (!confirm('⚠️ 最后确认：此操作不可撤销！\n\n真的要重置系统吗？')) {
        return;
    }
    
    fetch('/admin/reset', {
        method: 'POST',
        headers: {
            'Content-Type': 'application/json'
        },
        body: JSON.stringify({
            confirm_password: password
        })
    })
    .then(response => response.json())
    .then(data => {
        if (data.success) {
            showMessage('系统重置成功！页面将在3秒后刷新...', 'success');
            setTimeout(() => {
                window.location.reload();
            }, 3000);
        } else {
            showMessage('系统重置失败: ' + data.error, 'error');
        }
    })
    .catch(error => {
        showMessage('系统重置失败: ' + error.message, 'error');
    });
}

// 显示消息
function showMessage(text, type) {
    const messageElement = document.getElementById('admin-message');
    if (!messageElement) return;
    
    messageElement.textContent = text;
    messageElement.className = `message ${type}`;
    messageElement.style.display = 'block';
    
    setTimeout(() => {
        messageElement.style.display = 'none';
    }, 5000);
}

// 显示IP访问控制面板
function showIPAccessPanel() {
    // 这里可以实现IP访问控制功能
    // 为了简化，暂时跳转到原IP访问控制页面
    window.location.href = '/admin/ip-access';
}

// LOGO上传
document.addEventListener('DOMContentLoaded', function() {
    const logoUpload = document.getElementById('logo-upload');
    if (logoUpload) {
        logoUpload.addEventListener('change', function(e) {
            const file = e.target.files[0];
            if (file) {
                const formData = new FormData();
                formData.append('logo', file);
                
                fetch('/admin/upload-logo', {
                    method: 'POST',
                    body: formData
                })
                .then(response => response.json())
                .then(data => {
                    if (data.success) {
                        document.getElementById('logo_url').value = data.logo_url;
                        updateLogoPreview();
                        showMessage('LOGO上传成功！', 'success');
                    } else {
                        showMessage('LOGO上传失败: ' + data.error, 'error');
                    }
                })
                .catch(error => {
                    showMessage('LOGO上传失败: ' + error.message, 'error');
                });
            }
        });
    }
    
    // 监听LOGO URL变化
    const logoUrlInput = document.getElementById('logo_url');
    if (logoUrlInput) {
        logoUrlInput.addEventListener('input', updateLogoPreview);
    }
});

// 点击管理员面板外部关闭
document.addEventListener('click', function(e) {
    if (!adminPanelContainer) return;
    
    // 检查是否点击在管理员面板外部
    if (adminPanelContainer.style.display === 'block' &&
        !adminPanelContainer.contains(e.target) &&
        !adminBtn.contains(e.target)) {
        
        // 检查是否在任何输入框内
        const isInputClick = e.target.tagName === 'INPUT' ||
                           e.target.tagName === 'TEXTAREA' ||
                           e.target.tagName === 'SELECT' ||
                           e.target.tagName === 'BUTTON';
        
        if (!isInputClick) {
            closeAdminPanel();
        }
    }
});

// 阻止管理员面板内部点击事件冒泡
if (adminPanelContainer) {
    adminPanelContainer.addEventListener('click', function(e) {
        e.stopPropagation();
    });
}

