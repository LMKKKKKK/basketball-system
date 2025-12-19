let stream;
let video;
let canvas;

// 初始化摄像头
function initCamera() {
    video = document.getElementById('camera-video');
    canvas = document.getElementById('camera-canvas');
    const cameraContainer = document.getElementById('camera-container');
    const uploadContainer = document.getElementById('upload-container');

    // 切换选项卡样式
    document.getElementById('tab-upload').classList.remove('active');
    document.getElementById('tab-camera').classList.add('active');
    uploadContainer.classList.add('d-none');
    cameraContainer.classList.remove('d-none');

    // 检测摄像头权限
    if (navigator.mediaDevices && navigator.mediaDevices.getUserMedia) {
        navigator.mediaDevices.getUserMedia({ 
            video: { facingMode: 'environment' } // 优先使用后置摄像头
        })
        .then(function(s) {
            stream = s;
            video.srcObject = stream;
            video.play();
        })
        .catch(function(err) {
            alert('无法访问摄像头：' + err.message + '，请检查摄像头权限或使用上传图片功能');
            switchToUpload();
        });
    } else {
        alert('您的浏览器不支持摄像头功能，请升级浏览器或使用上传图片功能');
        switchToUpload();
    }
}

// 切换到上传图片
function switchToUpload() {
    const cameraContainer = document.getElementById('camera-container');
    const uploadContainer = document.getElementById('upload-container');

    // 切换选项卡样式
    document.getElementById('tab-camera').classList.remove('active');
    document.getElementById('tab-upload').classList.add('active');
    cameraContainer.classList.add('d-none');
    uploadContainer.classList.remove('d-none');

    // 停止摄像头流
    if (stream) {
        stream.getTracks().forEach(track => track.stop());
        video.srcObject = null;
        stream = null;
    }

    // 隐藏拍照预览和识别按钮
    const photoResult = document.getElementById('photo-result');
    const recognizeBtn = document.getElementById('recognize-photo-btn');
    photoResult.classList.add('d-none');
    recognizeBtn.classList.add('d-none');
}

// 拍照功能
function takePhoto() {
    const photoResult = document.getElementById('photo-result');
    const recognizeBtn = document.getElementById('recognize-photo-btn');

    // 设置画布尺寸与视频一致
    canvas.width = video.videoWidth;
    canvas.height = video.videoHeight;
    const context = canvas.getContext('2d');
    context.drawImage(video, 0, 0, canvas.width, canvas.height);

    // 显示预览图片和识别按钮
    photoResult.src = canvas.toDataURL('image/jpeg');
    photoResult.classList.remove('d-none');
    recognizeBtn.classList.remove('d-none');

    // 提示用户
    alert('拍照成功，点击识别按钮开始分析！');
}

// 识别拍照的图片
function recognizePhoto() {
    const loading = document.getElementById('loading');
    loading.style.display = 'block';

    // 将画布内容转为Blob
    canvas.toBlob(function(blob) {
        const formData = new FormData();
        formData.append('food_image', blob, 'food_photo.jpg');

        fetch('/food/upload', {
            method: 'POST',
            body: formData
        })
        .then(response => response.json())
        .then(data => {
            loading.style.display = 'none';
            if (data.status === 'success') {
                showResult(data.data);
            } else {
                alert('识别失败：' + data.msg);
            }
        })
        .catch(error => {
            loading.style.display = 'none';
            alert('识别失败：' + error.message);
        });
    }, 'image/jpeg', 0.9); // 压缩图片质量，加快上传速度
}

// 关闭摄像头
function closeCamera() {
    switchToUpload();
}