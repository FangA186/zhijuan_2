export default defineAppConfig({
  pages: [
    'pages/home/index',
    'pages/ppt/index',
    'pages/history/index',
    'pages/account/index',
    'pages/exam/prepare/index',
    'pages/exam/settings/index',
    'pages/exam/generate/index',
    'pages/exam/edit/index',
    'pages/exam/finalize/index',
    'pages/pricing/index',
    'pages/auth/index',
  ],
  window: {
    navigationStyle: 'custom',
    backgroundColor: '#fafafa',
    backgroundTextStyle: 'dark',
  },
  tabBar: {
    color: '#666d75',
    selectedColor: '#1d1e20',
    backgroundColor: '#ffffff',
    borderStyle: 'black',
    list: [
      {
        pagePath: 'pages/home/index',
        text: '首页',
        iconPath: 'assets/tabs/home.png',
        selectedIconPath: 'assets/tabs/home-active.png',
      },
      {
        pagePath: 'pages/ppt/index',
        text: 'PPT',
        iconPath: 'assets/tabs/ppt.png',
        selectedIconPath: 'assets/tabs/ppt-active.png',
      },
      {
        pagePath: 'pages/history/index',
        text: '历史',
        iconPath: 'assets/tabs/history.png',
        selectedIconPath: 'assets/tabs/history-active.png',
      },
      {
        pagePath: 'pages/account/index',
        text: '我的',
        iconPath: 'assets/tabs/account.png',
        selectedIconPath: 'assets/tabs/account-active.png',
      },
    ],
  },
});
