import Taro from '@tarojs/taro';
import { getApiBaseUrl } from './config';

export interface LocalPickedFile {
  name: string;
  path: string;
  size: number;
  source: 'wechat' | 'camera';
}

export async function pickWechatFiles(count = 3): Promise<LocalPickedFile[]> {
  try {
    const res = await Taro.chooseMessageFile({
      count,
      type: 'file',
      extension: ['docx', 'doc', 'pdf', 'png', 'jpg', 'jpeg'],
    });
    return res.tempFiles.map((f) => ({
      name: f.name || '微信文件',
      path: f.path,
      size: f.size || 0,
      source: 'wechat',
    }));
  } catch {
    return [];
  }
}

export async function pickCameraOrAlbum(count = 3): Promise<LocalPickedFile[]> {
  try {
    const res = await Taro.chooseMedia({
      count,
      mediaType: ['image'],
      sourceType: ['camera', 'album'],
    });
    return res.tempFiles.map((f, idx) => ({
      name: `拍照试卷_${idx + 1}.jpg`,
      path: f.tempFilePath,
      size: f.size || 0,
      source: 'camera',
    }));
  } catch {
    return [];
  }
}

export function readFileBase64(filePath: string): string {
  const fs = Taro.getFileSystemManager();
  return fs.readFileSync(filePath, 'base64') as string;
}

export async function downloadAndOpenDoc(relativeOrFullUrl: string, fileType?: 'doc' | 'docx' | 'pdf' | 'pptx') {
  const base = getApiBaseUrl();
  const root = base.replace(/\/v1$/, '');
  const url = /^https?:\/\//i.test(relativeOrFullUrl)
    ? relativeOrFullUrl
    : `${relativeOrFullUrl.startsWith('/v1') ? root : base}${relativeOrFullUrl.startsWith('/') ? '' : '/'}${relativeOrFullUrl}`;
  Taro.showLoading({ title: '正在准备文件…' });
  try {
    const res = await Taro.downloadFile({ url });
    if (res.statusCode !== 200) {
      throw new Error('文件下载失败，请先确认文档已生成');
    }
    await Taro.openDocument({
      filePath: res.tempFilePath,
      fileType,
      showMenu: true,
    });
  } finally {
    Taro.hideLoading();
  }
}
