namespace Saganrpg.Core.Ui
{
    public static class ItemLabels
    {
        /// <summary>Master's EquipmentScreen label: the name, plus " xN" when there is more than one.</summary>
        public static string Inventory(string name, int quantity) =>
            quantity <= 1 ? name : $"{name} x{quantity}";
    }
}
