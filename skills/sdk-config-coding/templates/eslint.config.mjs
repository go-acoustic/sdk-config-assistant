import globals from "globals";
import airbnbBase from "./eslint-airbnb-base.mjs";
import stylistic from "@stylistic/eslint-plugin";

export default [
    // Formatting rules come from ESLint Stylistic (moved out of ESLint core)
    { plugins: { "@stylistic": stylistic } },
    // Frozen airbnb-base rule set (eslint-config-airbnb-base 15.0.0 without its import/* rules),
    // copied beside this file because airbnb-base and eslint-plugin-import don't support ESLint 10
    ...airbnbBase,
    // Do not lint the config files as they use ES6 modules and technically import isn't
    // allowed, although it works fine, so long as the file extension is .mjs
    { ignores: ["eslint.config.mjs", "eslint-airbnb-base.mjs"] },
    // Do not lint the Releases folder
    { ignores: ["node_modules", "assets", ".claude"] },
    {
        languageOptions: {
            globals: {
                // Import standard browser global variables
                ...globals.browser,
                // Commonly used UIC objects as globals
                TLT: "readonly",
                dataLayer: "readonly",
                WebAnalytics: "readonly",
                Cust: "readonly",
                importScripts: "readonly",
                pako: "readonly",
                prestashop: "readonly"
            },
            // We no longer support IE11
            ecmaVersion: 2020,
            sourceType: "script",
        },

        rules: {
            // Ignore parameter reassignment in common cases
            "no-param-reassign": ["error", {
                props: true,
                ignorePropertyModificationsFor: [
                    "element",
                    "targetObj",
                    "domCapture",
                    "msgObj",
                    "headers",
                    "xhr",
                    "obj",
                    "msg",
                    "signal",
                    "thisSig"
                ],
            }],
            // Ignore underscore dangle in common cases
            "no-underscore-dangle": ["error", {
                allow: [
                    "_xhr",
                    "_vis_opt_experiment_id",
                    "_vwo_exp",
                    "_getQueue",
                    "__isProxied",
                    "__tempDataLayer",
                    "__istrackingPush",
                    "cache_"
                ]
            }],
            // Ignore unused vars in common cases
            "no-unused-vars": ["error", { "argsIgnorePattern": "^signal$|^help$|^event$", "varsIgnorePattern": "^configureSDK$|^targetSDK$|^initLogSignal$" }],
            "@stylistic/quotes": ["error", "double", { avoidEscape: true }], // Prefer double quotes
            "@stylistic/indent": ["error", 4, { SwitchCase: 0 }], // Indent 4 spaces
            "one-var": ["error", { var: "consecutive", let: "never", const: "never" }],
            "@stylistic/brace-style": ["error", "1tbs", { allowSingleLine: true }], // 1tbs curly braces style
            "object-shorthand": ["error", "never"],
            "func-names": ["error", "never"],
            strict: "off",
            "prefer-destructuring": "off",
            "no-console": "off",
            radix: ["error", "as-needed"],
            "@stylistic/max-len": "off",
            "@stylistic/comma-dangle": ["error", "only-multiline"],
            "no-var": "off",
            "@stylistic/no-multi-spaces": ["error", { ignoreEOLComments: true, exceptions: { Property: true }, includeTabs: false }],
            "prefer-rest-params": "off",
            "no-plusplus": ["error", { allowForLoopAfterthoughts: true }],
            "no-continue": "off",
            "prefer-template": "off",
            "prefer-arrow-callback": "off",
            "@stylistic/wrap-iife": ["error", "outside"],
            "prefer-object-spread": "off",
            "@stylistic/linebreak-style": "off",
            "no-multi-assign": ["error", { ignoreNonDeclaration: true }],
            "@stylistic/padded-blocks": ["error", "never"],
            "prefer-spread": "off",
            "no-cond-assign": ["error", "except-parens"],
            camelcase: ["error", { allow: ["TLT_custom"] }],
            // "consistent-return": "off"
            // "@stylistic/object-property-newline": ["error", { allowAllPropertiesOnSameLine: false }],
            // "@stylistic/object-curly-newline": ["error", { multiline: true, minProperties: 3, consistent: true }],
            "@stylistic/object-curly-newline": "off",
            "@stylistic/object-property-newline": ["error", { "allowAllPropertiesOnSameLine": true }],
            "@stylistic/array-bracket-newline": ["error", { "minItems": 2 }],
            "@stylistic/array-element-newline": ["error", { "minItems": 2 }],
            "no-restricted-syntax": ["off", "ForOfStatement"]
        },
    }
];
