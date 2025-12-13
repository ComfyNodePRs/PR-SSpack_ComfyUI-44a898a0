import { app } from "../../../scripts/app.js";
import { LoraInfoDialog } from "../../ComfyUI-Custom-Scripts/js/modelInfo.js";

const infoHandlers = {
    "SSLoraSelector": true,
    "SSRandomLoraApplier": true
}

app.registerExtension({
    name: "SS_LoRA_Selector.LoraInfo",
    beforeRegisterNodeDef(nodeType) {
        if (!infoHandlers[nodeType.comfyClass]) {
            return;
        }
        const getExtraMenuOptions = nodeType.prototype.getExtraMenuOptions;
        nodeType.prototype.getExtraMenuOptions = function (_, options) {
            let value = this.widgets[0].value;
            if (!value) {
                return;
            }
            if (value.content) {
                value = value.content;
            }
            options.unshift({
                content: "View info...",
                callback: async () => {
                    new LoraInfoDialog(value).show("loras", value);
                },
            });

            return getExtraMenuOptions?.apply(this, arguments);
        };
    }
});