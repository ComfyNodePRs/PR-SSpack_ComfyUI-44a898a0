import { app } from "../../../scripts/app.js";
import { ComfyWidgets } from "../../../scripts/widgets.js";
import { $el } from "../../../scripts/ui.js";
import { api } from "../../../scripts/api.js";

const LORA_SELECTOR = "SSLoraSelector";
const IMAGE_WIDTH = 384;
const IMAGE_HEIGHT = 384;

function getType(node) {
	if (node.type === LORA_SELECTOR) {
		return "loras";
	}
	return null;
}

function getWidgetName(index) {
	return `lora_name_${index}`;
}

function encodeRFC3986URIComponent(str) {
	return encodeURIComponent(str).replace(/[!'()*]/g, (c) => `%${c.charCodeAt(0).toString(16).toUpperCase()}`);
}

const calculateImagePosition = (el, bodyRect) => {
    let { top, left, right } = el.getBoundingClientRect();
    const { width: bodyWidth, height: bodyHeight } = bodyRect;

    const isSpaceRight = right + IMAGE_WIDTH <= bodyWidth;
    if (isSpaceRight) {
        left = right;
    } else {
        left -= IMAGE_WIDTH;
    }

    top = top - IMAGE_HEIGHT / 2;
    if (top + IMAGE_HEIGHT > bodyHeight) {
        top = bodyHeight - IMAGE_HEIGHT;
    }
    if (top < 0) {
        top = 0;
    }

    return { left: Math.round(left), top: Math.round(top), isLeft: !isSpaceRight };
};

function showImage(relativeToEl, imageEl) {
    const bodyRect = document.body.getBoundingClientRect();
    if (!bodyRect) return;

    const { left, top, isLeft } = calculateImagePosition(relativeToEl, bodyRect);

    imageEl.style.left = `${left}px`;
    imageEl.style.top = `${top}px`;

    if (isLeft) {
        imageEl.classList.add("left");
    } else {
        imageEl.classList.remove("left");
    }

    document.body.appendChild(imageEl);
}

let imagesByType = {};
const loadImageList = async (type) => {
    try {
        console.log(`Loading images for ${type}...`);
        const response = await api.fetchApi(`/pysssss/images/${type}`);
        if (!response.ok) {
            throw new Error(`Failed to fetch images: ${response.status} ${response.statusText}`);
        }
        imagesByType[type] = await response.json();
        console.log(`Loaded ${Object.keys(imagesByType[type]).length} images for ${type}`);
    } catch (error) {
        console.error(`Error loading images for ${type}:`, error);
        imagesByType[type] = {};
    }
};

app.registerExtension({
    name: "SSpack.BetterLoras",
    async init() {
        console.log("Initializing SSpack.BetterLoras extension");
        const displayOptions = { "List (normal)": 0, "Tree (subfolders)": 1, "Thumbnails (grid)": 2 };
        const displaySetting = app.ui.settings.addSetting({
            id: "SSpack.BetterLoras.Submenu",
            name: "🦅SS LoRA loader display mode",
            defaultValue: 1,
            type: "combo",
            options: (value) => {
                value = +value;
                return Object.entries(displayOptions).map(([k, v]) => ({
                    value: v,
                    text: k,
                    selected: v === value,
                }));
            },
        });

        $el("style", {
            textContent: `
                .pysssss-combo-image {
                    position: absolute;
                    left: 0;
                    top: 0;
                    width: ${IMAGE_WIDTH}px;
                    height: ${IMAGE_HEIGHT}px;
                    object-fit: contain;
                    object-position: top left;
                    z-index: 9999;
                }
                .pysssss-combo-image.left {
                    object-position: top right;
                }
                .pysssss-combo-folder { opacity: 0.7 }
                .pysssss-combo-folder-arrow { display: inline-block; width: 15px; }
                .pysssss-combo-folder:hover { background-color: rgba(255, 255, 255, 0.1); }
                .pysssss-combo-prefix { display: none }

                /* Special handling for when the filter input is populated to revert to normal */
                .litecontextmenu:has(input:not(:placeholder-shown)) .pysssss-combo-folder-contents {
                    display: block !important;
                }
                .litecontextmenu:has(input:not(:placeholder-shown)) .pysssss-combo-folder { 
                    display: none;
                }
                .litecontextmenu:has(input:not(:placeholder-shown)) .pysssss-combo-prefix { 
                    display: inline;
                }
                .litecontextmenu:has(input:not(:placeholder-shown)) .litemenu-entry { 
                    padding-left: 2px !important;
                }

                /* Grid mode */
                .pysssss-combo-grid {
                    display: grid;
                    grid-template-columns: repeat(auto-fit, minmax(250px, 1fr));
                    gap: 10px;
                    overflow-x: hidden;
                    max-width: 60vw;
                }
                .pysssss-combo-grid .comfy-context-menu-filter {
                    grid-column: 1 / -1;
                    position: sticky;
                    top: 0;
                }
                .pysssss-combo-grid .litemenu-entry {
                    word-break: break-word;
                    display: flex;
                    flex-direction: column;
                    justify-content: space-between;
                    align-items: center;
                }
                .pysssss-combo-grid .litemenu-entry:before {
                    content: "";
                    display: block;
                    width: 100%;
                    height: 250px;
                    background-size: contain;
                    background-position: center;
                    background-repeat: no-repeat;
                    background-image: var(--background-image, none);
                }
            `,
            parent: document.body,
        });

        // CSS for grid items
        const gridStyle = document.createElement("style");
        gridStyle.textContent = `
            .pysssss-combo-thumbnails {
                display: grid !important;
                grid-template-columns: repeat(auto-fill, minmax(160px, 1fr)) !important;
                grid-gap: 5px !important;
                padding: 5px !important;
                max-height: 80vh !important;
                overflow-y: auto !important;
            }
            .pysssss-combo-thumbnails .litemenu-entry {
                display: flex !important;
                flex-direction: column !important;
                align-items: center !important;
                justify-content: flex-end !important;
                text-align: center !important;
                height: 160px !important;
                background-size: cover !important;
                background-position: center !important;
                background-repeat: no-repeat !important;
                background-image: var(--background-image) !important;
                color: white !important;
                text-shadow: 0 0 4px black, 0 0 4px black, 0 0 4px black, 0 0 4px black !important;
                position: relative !important;
                padding: 5px !important;
                word-break: break-word !important;
                white-space: normal !important;
            }
            .pysssss-combo-thumbnails .litemenu-entry:before {
                content: '' !important;
                position: absolute !important;
                bottom: 0 !important;
                left: 0 !important;
                right: 0 !important;
                height: 40px !important;
                background: linear-gradient(0deg, rgba(0,0,0,0.7) 0%, rgba(0,0,0,0) 100%) !important;
            }
            .pysssss-combo-folder {
                grid-column: 1 / -1 !important;
            }
        `;
        document.head.appendChild(gridStyle);

        // Load image lists
        await loadImageList("loras");

        // Create image host element
        const imageHost = $el("img.pysssss-combo-image");

        // コンテキストメニューの監視
        const mutationObserver = new MutationObserver((mutations) => {
            // 現在のノードを取得
            const node = app.canvas.current_node;
            if (!node || getType(node) !== "loras") {
                return;
            }

            // LiteGraphのコンテキストメニューを検出
            for (const mutation of mutations) {
                // ノードが追加されたときだけ処理
                for (const added of mutation.addedNodes) {
                    if (added.classList?.contains("litecontextmenu")) {
                        const overWidget = app.canvas.getWidgetAtCursor();
                        
                        // どのLORAウィジェットかをチェック (lora_name_1/2/3)
                        if (overWidget?.name && overWidget.name.startsWith("lora_name_")) {
                            console.log(`Context menu detected for widget: ${overWidget.name}`);
                            requestAnimationFrame(() => {
                                // メニューにフィルター入力があるか確認
                                if (!added.querySelector(".comfy-context-menu-filter")) return;

                                // 表示設定に基づいてメニューを更新
                                if (displaySetting.value == 1) {
                                    updateMenu(added, "loras", true); // ツリーモード
                                } else if (displaySetting.value == 2) {
                                    updateMenu(added, "loras", false, true); // グリッドモード
                                } else {
                                    // 通常表示の場合もサムネイルハンドラを追加
                                    updateMenu(added, "loras");
                                }
                            });
                        }
                    }
                }
            }
        });

        // メニューの位置を調整する関数
        const positionMenu = (menu, fillWidth) => {
            // 最適な位置を計算
            let left = app.canvas.last_mouse[0] - 10;
            let top = app.canvas.last_mouse[1] - 10;

            const body_rect = document.body.getBoundingClientRect();
            const root_rect = menu.getBoundingClientRect();

            if (body_rect.width && left > body_rect.width - root_rect.width - 10) left = body_rect.width - root_rect.width - 10;
            if (body_rect.height && top > body_rect.height - root_rect.height - 10) top = body_rect.height - root_rect.height - 10;

            menu.style.left = `${left}px`;
            menu.style.top = `${top}px`;
            if (fillWidth) {
                menu.style.right = "10px";
            }
        };

        // メニューを更新する関数
        const updateMenu = async (menu, type, isTree = false, isGrid = false) => {
            console.log(`Updating menu for ${type}`);
            // 高さを制限してスクリーンからはみ出さないようにする
            const position = menu.getBoundingClientRect();
            const maxHeight = window.innerHeight - position.top - 20;
            menu.style.maxHeight = `${maxHeight}px`;

            const images = imagesByType[type];
            if (!images || Object.keys(images).length === 0) {
                console.warn(`No images found for ${type}`);
            } else {
                console.log(`Found ${Object.keys(images).length} images for ${type}`);
            }
            
            const items = menu.querySelectorAll(".litemenu-entry");
            console.log(`Found ${items.length} menu items`);

            // 画像ハンドラーを追加する関数
            const addImageHandler = (item) => {
                let text = item.getAttribute("data-value")?.trim() || item.textContent.trim();
                // Handle both string and object formats used by newer Config UI
                if (typeof text === 'object' && text !== null && "content" in text) {
                    text = text.content;
                }
                if (images && images[text]) {
                    console.log(`Adding image handler for ${text}: ${images[text]}`);
                    const textNode = document.createTextNode(" *");
                    item.appendChild(textNode);

                    try {
                        const imageUrl = `/pysssss/view/${encodeRFC3986URIComponent(images[text])}?${+new Date()}`;
                        console.log(`Image URL: ${imageUrl}`);
                        
                        item.addEventListener(
                            "mouseover",
                            () => {
                                imageHost.src = imageUrl;
                                imageHost.onerror = () => {
                                    console.error(`Failed to load image for ${text}`);
                                    imageHost.remove();
                                };
                                showImage(item, imageHost);
                            },
                            { passive: true }
                        );
                        item.addEventListener(
                            "mouseout",
                            () => {
                                imageHost.remove();
                            },
                            { passive: true }
                        );
                        item.addEventListener(
                            "click",
                            () => {
                                imageHost.remove();
                            },
                            { passive: true }
                        );
                    } catch (error) {
                        console.error(`Error setting up image handler for ${text}:`, error);
                    }
                }
            };

            // ツリー構造を作成する関数
            const createTree = () => {
                console.log("Creating tree structure");
                // フォルダ構造を格納するマップを作成
                const folderMap = new Map();
                const rootItems = [];
                const splitBy = (navigator.platform || navigator.userAgent).includes("Win") ? /\/|\\/ : /\//;
                const itemsSymbol = Symbol("items");

                // アイテムをフォルダ構造に整理
                for (const item of items) {
                    let value = item.getAttribute("data-value")?.trim() || item.textContent.trim();
                    // Handle both string and object formats used by newer Config UI
                    if (typeof value === 'object' && value !== null && "content" in value) {
                        value = value.content;
                    }
                    if (value === "None") {
                        rootItems.push(item);
                        continue;
                    }
                    
                    const path = value.split(splitBy);
                    console.log(`Processing item: ${value}, path: ${JSON.stringify(path)}`);

                    // 表示テキストからパスを削除
                    item.textContent = path[path.length - 1];
                    if (path.length > 1) {
                        // フィルタリングのためにプレフィックスパスを追加
                        const prefix = $el("span.pysssss-combo-prefix", {
                            textContent: path.slice(0, -1).join("/") + "/",
                        });
                        item.prepend(prefix);
                    }

                    addImageHandler(item);

                    if (path.length === 1) {
                        rootItems.push(item);
                        continue;
                    }

                    // 一時的に現在の位置からアイテムを削除
                    item.remove();

                    // フォルダ階層を作成
                    let currentLevel = folderMap;
                    for (let i = 0; i < path.length - 1; i++) {
                        const folder = path[i];
                        if (!currentLevel.has(folder)) {
                            currentLevel.set(folder, new Map());
                        }
                        currentLevel = currentLevel.get(folder);
                    }

                    // 最も深いフォルダに実際のアイテムを格納
                    if (!currentLevel.has(itemsSymbol)) {
                        currentLevel.set(itemsSymbol, []);
                    }
                    currentLevel.get(itemsSymbol).push(item);
                }

                // フォルダ要素を作成する関数
                const createFolderElement = (name) => {
                    const folder = $el("div.litemenu-entry.pysssss-combo-folder", {
                        innerHTML: `<span class="pysssss-combo-folder-arrow">▶</span> ${name}`,
                        style: { paddingLeft: "5px" },
                    });
                    return folder;
                };

                // フォルダ構造を挿入する関数
                const insertFolderStructure = (parentElement, map, level = 0) => {
                    console.log(`Inserting folder structure at level ${level}, items: ${map.size}`);
                    for (const [folderName, content] of map.entries()) {
                        if (folderName === itemsSymbol) continue;

                        const folderElement = createFolderElement(folderName);
                        folderElement.style.paddingLeft = `${level * 10 + 5}px`;
                        parentElement.appendChild(folderElement);

                        const childContainer = $el("div.pysssss-combo-folder-contents", {
                            style: { display: "none" },
                        });

                        // このフォルダ内のアイテムを追加
                        const items = content.get(itemsSymbol) || [];
                        console.log(`Adding ${items.length} items to folder ${folderName}`);
                        for (const item of items) {
                            item.style.paddingLeft = `${(level + 1) * 10 + 14}px`;
                            childContainer.appendChild(item);
                        }

                        // サブフォルダを再帰的に追加
                        insertFolderStructure(childContainer, content, level + 1);
                        parentElement.appendChild(childContainer);

                        // フォルダのクリックハンドラーを追加
                        folderElement.addEventListener("click", (e) => {
                            e.stopPropagation();
                            const arrow = folderElement.querySelector(".pysssss-combo-folder-arrow");
                            const contents = folderElement.nextElementSibling;
                            if (contents.style.display === "none") {
                                contents.style.display = "block";
                                arrow.textContent = "▼";
                            } else {
                                contents.style.display = "none";
                                arrow.textContent = "▶";
                            }
                        });
                    }
                };

                // ルートアイテムを追加
                console.log(`Adding ${rootItems.length} root items`);
                const parentElement = items[0]?.parentElement || menu;
                for (const item of rootItems) {
                    if (item.parentElement !== parentElement) {
                        parentElement.appendChild(item);
                    }
                }
                
                // フォルダ構造を挿入
                insertFolderStructure(parentElement, folderMap);
                positionMenu(menu);
            };

            // 画像データを追加する関数
            const addImageData = (item) => {
                let text = item.getAttribute("data-value")?.trim() || item.textContent.trim();
                // Handle both string and object formats used by newer Config UI
                if (typeof text === 'object' && text !== null && "content" in text) {
                    text = text.content;
                }
                if (images && images[text]) {
                    try {
                        const imageUrl = `/pysssss/view/${encodeRFC3986URIComponent(images[text])}`;
                        console.log(`Setting background image for ${text}: ${imageUrl}`);
                        item.style.setProperty("--background-image", `url(${imageUrl})`);
                        
                        // 画像の読み込みをテスト
                        const testImg = new Image();
                        testImg.onerror = () => {
                            console.error(`Failed to load background image for ${text}`);
                            item.style.setProperty("--background-image", "none");
                        };
                        testImg.src = imageUrl;
                    } catch (error) {
                        console.error(`Error setting background image for ${text}:`, error);
                        item.style.setProperty("--background-image", "none");
                    }
                }
            };

            // 表示モードに基づいて処理
            if (isTree) {
                // ツリーモード
                createTree();
            } else if (isGrid) {
                // グリッドモード
                menu.classList.add("pysssss-combo-thumbnails");
                for (const item of items) {
                    addImageData(item);
                }
                positionMenu(menu, true);
            } else {
                // リストモード
                for (const item of items) {
                    addImageHandler(item);
                }
            }
        };

        // ノードが追加されたときの処理
        const onNodeCreated = app.graph.onNodeAdded;
        app.graph.onNodeAdded = function(node) {
            const result = onNodeCreated?.apply(this, arguments);
            
            // SSLoraSelector ノードのみに適用
            if (getType(node) === "loras") {
                // 各lora_nameウィジェットを処理
                for (let i = 1; i <= 3; i++) {
                    const widgetName = getWidgetName(i);
                    const widget = node.widgets.find(w => w.name === widgetName);
                    
                    if (widget && !widget._enhanced) {
                        widget._enhanced = true;
                        // 元のshowMenu関数を保存
                        const origShowMenu = widget.showMenu;
                        widget.showMenu = function() {
                            const menu = origShowMenu.apply(this, arguments);
                            if (!menu) return null;
                            
                            // メニューが表示された後に処理を実行
                            requestAnimationFrame(() => {
                                updateMenu(menu.element, "loras");
                            });
                            
                            return menu;
                        };
                    }
                }
            }
            
            return result;
        };
        
        // 既存のノードを処理
        for (const node of app.graph._nodes) {
            if (getType(node) === "loras") {
                for (let i = 1; i <= 3; i++) {
                    const widgetName = getWidgetName(i);
                    const widget = node.widgets.find(w => w.name === widgetName);
                    
                    if (widget && !widget._enhanced) {
                        widget._enhanced = true;
                        const origShowMenu = widget.showMenu;
                        widget.showMenu = function() {
                            const menu = origShowMenu.apply(this, arguments);
                            if (!menu) return null;
                            
                            requestAnimationFrame(() => {
                                updateMenu(menu.element, "loras");
                            });
                            
                            return menu;
                        };
                    }
                }
            }
        }
        
        // ドキュメントの変更を監視
        mutationObserver.observe(document.body, { childList: true, subtree: false });
    },
});
